"""Synthetic assessments under SI 2014/1230 regs 52 and 55(1)-(2)(a)."""

import numpy as np
import pandas as pd
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_uk import CountryTaxBenefitSystem, Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
ELEMENT = "uc_initial_transitional_element"


def _assessments(*rows):
    """Build independent one-adult benefit units in a single calculation."""
    people, families, homes = {}, {}, {}
    for i, (
        country,
        qualified,
        start,
        legacy,
        indicative,
        maximum,
        deduction,
    ) in enumerate(rows):
        member = f"adult{i}"
        people[member] = {"age": {"2025": 40}}
        homes[f"home{i}"] = {"members": [member], "country": {"2025": country}}
        facts = {
            "uc_qualifying_migration_claim": qualified,
            "uc_migration_first_assessment_start": start,
            "uc_migration_total_legacy_amount": legacy,
            "uc_migration_indicative_amount": indicative,
            "uc_migration_maximum_amount": maximum,
            "uc_migration_income_deduction": deduction,
        }
        families[f"family{i}"] = {
            "members": [member],
            **{
                key: {"2025": value}
                for key, value in facts.items()
                if value is not None
            },
        }
    return Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )


def test_mixed_assessments_stay_with_their_claim_and_month():
    """Check strict comparison, geographical scope, opt-in and missing facts."""
    july = "2025-07-21"
    sim = _assessments(
        ("ENGLAND", True, july, 600, 400, None, None),
        ("SCOTLAND", True, july, 600, 0, 400, 475),
        ("WALES", True, july, 0, 0, 400, 475),
        ("ENGLAND", True, july, 600, 600, None, None),
        ("ENGLAND", True, july, 600, 601, None, None),
        ("ENGLAND", False, july, 600, 400, None, None),
        ("UNKNOWN", True, july, 600, 400, None, None),
        ("NORTHERN_IRELAND", True, july, 600, 400, None, None),
        ("WALES", True, "2025-08-20", 600, 0, 400, 325),
        ("WALES", True, july, 600, 0, 400, None),
        ("WALES", True, july, None, 0, 400, 475),
        ("WALES", True, july, 600, None, 400, 475),
        ("WALES", True, july, 600.01, 600, None, None),
    )
    amounts = sim.calculate(ELEMENT, "2025-07")
    np.testing.assert_allclose(amounts, [200, 675, *([0] * 10), 0.01], atol=0.0001)
    assert 400 + amounts[1] - 475 == 600
    august = sim.calculate(ELEMENT, "2025-08")
    np.testing.assert_array_equal(august, [0] * 8 + [600] + [0] * 4)
    np.testing.assert_allclose(sim.calculate(ELEMENT, "2025"), amounts + august)
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2026"), np.zeros(13))


@settings(max_examples=12, deadline=None, derandomize=True)
@given(
    legacy=st.integers(1, 300_000),
    maximum=st.integers(1, 300_000),
    deduction=st.integers(0, 400_000),
)
@example(legacy=60_000, maximum=40_000, deduction=47_500)
@example(legacy=60_001, maximum=60_000, deduction=0)
@example(legacy=60_000, maximum=40_000, deduction=40_000)
def test_uncapped_assessment_preserves_higher_entitlement(legacy, maximum, deduction):
    """With no cap, the protected award must equal the larger award in pence."""
    indicative = max(maximum - deduction, 0)
    sim = _assessments(
        (
            "ENGLAND",
            True,
            "2025-04-17",
            legacy / 100,
            indicative / 100,
            maximum / 100,
            deduction / 100,
        ),
    )
    element = round(float(sim.calculate(ELEMENT, "2025-04")[0]) * 100)
    assert element >= 0
    assert (element > 0) == (legacy > indicative)
    assert maximum + element - deduction == max(legacy, indicative)


@pytest.mark.parametrize(
    "missing",
    [
        "uc_qualifying_migration_claim",
        "uc_migration_first_assessment_start",
        "uc_migration_total_legacy_amount",
        "uc_migration_indicative_amount",
        "uc_migration_maximum_amount",
        "uc_migration_income_deduction",
    ],
)
def test_prior_year_fact_cannot_complete_an_assessment(missing):
    """Even a matching fact belongs to the year for which the caller supplied it."""
    assessment = {
        "uc_qualifying_migration_claim": True,
        "uc_migration_first_assessment_start": "2025-07-21",
        "uc_migration_total_legacy_amount": 600,
        "uc_migration_indicative_amount": 0,
        "uc_migration_maximum_amount": 400,
        "uc_migration_income_deduction": 475,
    }
    family = {"members": ["adult"]}
    for name, value in assessment.items():
        family[name] = {"2024" if name == missing else "2025": value}
    sim = Simulation(
        situation={
            "people": {"adult": {"age": {"2025": 40}}},
            "benunits": {"family": family},
            "households": {"home": {"members": ["adult"]}},
        }
    )
    assert sim.calculate(ELEMENT, "2025-07")[0] == 0


def _migration_frame():
    return pd.DataFrame(
        {
            "person_id__2025": [1, 2],
            "person_benunit_id__2025": [1, 2],
            "person_household_id__2025": [1, 2],
            "age__2025": 40,
            "region__2025": "LONDON",
            "uc_qualifying_migration_claim__2025": True,
            "uc_migration_first_assessment_start__2025": "2025-07-21",
            "uc_migration_total_legacy_amount__2025": 600,
            "uc_migration_indicative_amount__2025": 400,
        }
    )


def test_missing_dataframe_flag_does_not_establish_a_qualifying_claim():
    frame = _migration_frame()
    frame["uc_qualifying_migration_claim__2025"] = [True, np.nan]

    sim = Simulation(dataset=frame)
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [200, 0])


def test_dataframe_rejects_nan_migration_amount():
    frame = _migration_frame()
    frame["uc_migration_indicative_amount__2025"] = [400, np.nan]

    with pytest.raises(ValueError, match="uc_migration_indicative_amount.*NaN"):
        Simulation(dataset=frame)


def test_indicative_amount_documentation_excludes_temporary_uplift():
    variable = CountryTaxBenefitSystem().get_variable("uc_migration_indicative_amount")
    documentation = variable.documentation or ""
    assert (
        "Exclude the temporary £86.67 monthly standard allowance uplift"
        in documentation
    )
    assert "SI 2020/371 reg 3(3)" in documentation
    assert "SI 2021/313 reg 2(2)" in documentation
    assert (
        "https://www.legislation.gov.uk/uksi/2020/371/regulation/3"
        in variable.reference
    )
    assert (
        "https://www.legislation.gov.uk/uksi/2021/313/regulation/2"
        in variable.reference
    )


def _london_dataset():
    return UKSingleYearDataset(
        fiscal_year=2024,
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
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
    )


def test_projection_does_not_supply_a_missing_legacy_assessment():
    base = _london_dataset()
    base.benunit["uc_migration_total_legacy_amount"] = 600
    extended = extend_single_year_dataset(base, parameters, end_year=2025)
    claim = extended[2025].benunit
    claim["uc_qualifying_migration_claim"] = True
    claim["uc_migration_first_assessment_start"] = "2025-07-21"
    claim["uc_migration_indicative_amount"] = 400

    assert Simulation(dataset=extended).calculate(ELEMENT, "2025-07")[0] == 0
    assert "uc_migration_total_legacy_amount" not in claim


@pytest.mark.parametrize(
    "indicative, details, expected",
    [
        (400, {}, 200),
        (
            0,
            {"uc_migration_maximum_amount": 400, "uc_migration_income_deduction": 475},
            675,
        ),
    ],
)
def test_reset_and_uprating_keep_the_claim_year_assessment(
    indicative, details, expected
):
    extended = extend_single_year_dataset(_london_dataset(), parameters, end_year=2025)
    claim = extended[2025].benunit
    claim["uc_qualifying_migration_claim"] = True
    claim["uc_migration_first_assessment_start"] = "2025-07-21"
    claim["uc_migration_total_legacy_amount"] = 600
    claim["uc_migration_indicative_amount"] = indicative
    for name, value in details.items():
        claim[name] = value
    assert Simulation(dataset=extended).calculate(ELEMENT, "2025-07")[0] == expected

    extended.reset_uprating()
    uprated = apply_uprating(extended, parameters)

    assert Simulation(dataset=uprated).calculate(ELEMENT, "2025-07")[0] == expected


def test_zero_element_does_not_identify_an_incomplete_assessment():
    """Check input presence and the output together, to a fraction of a penny."""
    # Two zero outputs have different input histories. A genuine nil with a
    # one-penny excess pays the legacy amount plus the penny. Without details
    # even an explicit nil is incomplete.
    cases = (
        (320, 180, 0),
        (None, 500.01, 0),
        (0, 500.01, 320.01),
        (0, None, 0),
        (319.99, 180.01, 0.01),
    )
    sim = _assessments(
        *(
            ("SCOTLAND", True, "2025-03-31", 320, award, 500, deduction)
            for award, deduction, _ in cases
        )
    )
    np.testing.assert_allclose(
        sim.calculate("uc_migration_indicative_amount", "2025"),
        [320, -1, 0, 0, 319.99],
        rtol=0,
        atol=0.0001,
    )
    np.testing.assert_allclose(
        sim.calculate("uc_migration_income_deduction", "2025"),
        [180, 500.01, 500.01, -1, 180.01],
        rtol=0,
        atol=0.0001,
    )
    for period in ("2025-03", "2025"):
        np.testing.assert_allclose(
            sim.calculate(ELEMENT, period),
            [result for _, _, result in cases],
            rtol=0,
            atol=0.0001,
        )
