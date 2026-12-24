"""The assessment phase of Employment and Support Allowance usually lasts 13
weeks, so the model counts is_in_esa_assessment_phase only in a year it is
supplied for. The engine carries an input into later years that have none, and
that must not keep exempting a non-dependant under 25 (HB Regs 2006 reg
74(8)(a))."""

import numpy as np
import pandas as pd

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset

YEARS = (2018, 2019, 2020)


def council_tenant_and_son(phase):
    """A council tenant and a son of 22 on income-related ESA in every year.
    ``phase`` is the assessment-phase input by year."""

    def every_year(value):
        return {year: value for year in YEARS}

    return Simulation(
        situation={
            "people": {
                "claimant": {"age": every_year(45)},
                "son": {
                    "age": every_year(22),
                    "weekly_hours": every_year(0),
                    "current_education": every_year("NOT_IN_EDUCATION"),
                    "esa_includes_support_component": every_year(False),
                    "is_in_esa_assessment_phase": phase,
                },
            },
            "benunits": {
                "claimant_unit": {
                    "members": ["claimant"],
                    "would_claim_uc": every_year(False),
                },
                "son_unit": {
                    "members": ["son"],
                    "would_claim_uc": every_year(False),
                    "universal_credit_pre_benefit_cap": every_year(0),
                    "esa_income": every_year(3_000),
                },
            },
            "households": {
                "home": {
                    "members": ["claimant", "son"],
                    "region": every_year("SOUTH_EAST"),
                    "tenure_type": every_year("RENT_FROM_COUNCIL"),
                    "rent": every_year(5_000),
                }
            },
        }
    )


def deductions(simulation):
    return [
        simulation.calculate("housing_benefit_non_dep_deductions", year)[0]
        for year in YEARS
    ]


def test_the_exemption_lasts_only_for_the_year_supplied():
    # The lowest deduction: 15.60 x 52 = 811.20 in 2019-20 and 15.85 x 52 =
    # 824.20 in 2020-21.
    np.testing.assert_allclose(
        deductions(council_tenant_and_son({2018: True})),
        [0, 811.20, 824.20],
        atol=0.01,
    )


def test_a_value_supplied_for_each_year_counts_in_each():
    np.testing.assert_allclose(
        deductions(council_tenant_and_son({year: True for year in YEARS})),
        [0, 0, 0],
        atol=0.01,
    )


def test_a_projected_dataset_ends_the_exemption_after_its_first_year():
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 1],
                "age": [45, 22],
                "current_education": ["NOT_IN_EDUCATION"] * 2,
                "esa_income_reported": [0.0, 3_000.0],
                "esa_income_appointee_saving": [False, True],
                "is_in_esa_assessment_phase": [False, True],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2], "would_claim_uc": [False, False]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["SOUTH_EAST"],
                "tenure_type": ["RENT_FROM_COUNCIL"],
                "rent": [5_000.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2025,
    )
    simulation = Simulation(
        dataset=extend_single_year_dataset(dataset, parameters, end_year=2026)
    )
    # The award is saved for an appointee, so it goes on after the abolition of
    # income-related ESA in 2026 (SI 2025/1148 art. 3A).
    for year, exempt in [(2025, True), (2026, False)]:
        assert simulation.calculate("is_on_income_related_esa", year)[1]
        assert (
            simulation.calculate("housing_benefit_non_dep_deduction_exempt", year)[1]
            == exempt
        )
