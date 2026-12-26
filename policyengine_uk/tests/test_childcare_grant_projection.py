"""Childcare Grant assessments on synthetic student and child records."""

import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from policyengine_uk import Microsimulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)

ASSESSMENT = "childcare_grant_assessed_dependants_income"


def _family(year, assessment):
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 1],
                "person_household_id": [1, 1],
                "age": [24, 4],
                "is_parent": [True, False],
                "childcare_grant_full_time_student": [True, False],
                "childcare_grant_student_finance_eligible": [True, False],
                "would_claim_childcare_grant": [True, False],
                "childcare_expenses": [0.0, 25_000.0],
                "childcare_grant_household_income": [22_000.0, 0.0],
                ASSESSMENT: [assessment, -1.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=year,
    )


@settings(max_examples=5, deadline=None)
@given(pence=st.integers(min_value=0, max_value=5_000_000))
def test_assessment_belongs_only_to_its_reported_year(pence):
    income = pence / 100
    extended = extend_single_year_dataset(
        _family(2025, income), parameters, end_year=2027
    )
    assert extended[2025].person[ASSESSMENT].tolist() == [income, -1]
    for year in (2026, 2027):
        assert ASSESSMENT not in extended[year].person


def test_projected_childcare_grant_uses_household_proxy():
    sim = Microsimulation(dataset=_family(2025, 0.0))
    assert sim.calculate(ASSESSMENT, 2025).tolist() == [0, -1]
    # The £22,000 proxy exceeds the one-child cutoff. Reusing the prior
    # assessment of zero would instead pay the full grant.
    assert sim.calculate("childcare_grant_household_income", 2026).iloc[0] == 22_000
    assert sim.calculate("childcare_grant", 2026).tolist() == [0, 0]
    assert sim.calculate(ASSESSMENT, 2026).tolist() == [-1, -1]


@pytest.mark.parametrize("income, award", [(0.0, 10_380.24), (13_835.0, 6_272.24)])
def test_separately_reported_assessment_sets_the_later_grant(income, award):
    # Equal reports of zero are valid. A fresh £13,835 report reduces the
    # one-child maximum by £13,835 - £9,727 (SFE 2026/27, pp. 45–46).
    sim = Microsimulation(
        dataset=UKMultiYearDataset(datasets=[_family(2025, 0.0), _family(2026, income)])
    )
    assert sim.calculate(ASSESSMENT, 2026).tolist() == [income, -1]
    assert sim.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [award, 0], abs=0.001
    )


def test_reset_then_uprating_keeps_a_later_years_own_assessment():
    # Uprating after a reset keeps a fresh 2026 report. If it deleted the
    # report, the £22,000 proxy would exceed the cutoff and pay nothing.
    dataset = UKMultiYearDataset(datasets=[_family(2025, 0.0), _family(2026, 13_835.0)])
    dataset.reset_uprating()
    uprated = apply_uprating(dataset, parameters)
    assert uprated[2026].person[ASSESSMENT].tolist() == [13_835.0, -1]
    sim = Microsimulation(dataset=uprated)
    assert sim.calculate("childcare_grant", 2026).tolist() == pytest.approx(
        [6_272.24, 0], abs=0.001
    )
