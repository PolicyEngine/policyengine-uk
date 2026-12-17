"""Synthetic assessments under SI 2014/1230 regs 52 and 55(1)-(2)(a)."""

import numpy as np
import pandas as pd
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_core.data import Dataset
from policyengine_core.errors import SituationParsingError
from policyengine_core.simulations import SimulationBuilder
from policyengine_uk import CountryTaxBenefitSystem, Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
ELEMENT = "uc_initial_transitional_element"
CLAIM = "uc_migration_claim"
CLAIM_ROUTES = ["frame", "single", "multi", "core", "set_input", "situation", "builder"]


def _situation(*rows):
    """Build independent one-adult benefit units in a single calculation."""
    people, families, homes = {}, {}, {}
    for i, (
        country,
        claim,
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
            CLAIM: claim,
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
    return {"people": people, "benunits": families, "households": homes}


def _assessments(*rows):
    return Simulation(situation=_situation(*rows))


def test_mixed_assessments_stay_with_their_claim_and_month():
    """Check strict comparison, geographical scope, opt-in and missing facts."""
    july = "2025-07-21"
    sim = _assessments(
        ("ENGLAND", "QUALIFYING", july, 600, 400, None, None),
        ("SCOTLAND", "QUALIFYING", july, 600, 0, 400, 475),
        ("WALES", "QUALIFYING", july, 0, 0, 400, 475),
        ("ENGLAND", "QUALIFYING", july, 600, 600, None, None),
        ("ENGLAND", "QUALIFYING", july, 600, 601, None, None),
        ("ENGLAND", "NOT_QUALIFYING", july, 600, 400, None, None),
        ("UNKNOWN", "QUALIFYING", july, 600, 400, None, None),
        ("NORTHERN_IRELAND", "QUALIFYING", july, 600, 400, None, None),
        ("WALES", "QUALIFYING", "2025-08-20", 600, 0, 400, 325),
        ("WALES", "QUALIFYING", july, 600, 0, 400, None),
        ("WALES", "QUALIFYING", july, None, 0, 400, 475),
        ("WALES", "QUALIFYING", july, 600, None, 400, 475),
        ("WALES", "QUALIFYING", july, 600.01, 600, None, None),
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
            "QUALIFYING",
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
        CLAIM,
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
        CLAIM: "QUALIFYING",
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
            f"{CLAIM}__2025": "QUALIFYING",
            "uc_migration_first_assessment_start__2025": "2025-07-21",
            "uc_migration_total_legacy_amount__2025": 600,
            "uc_migration_indicative_amount__2025": 400,
        }
    )


class _CoreClaims(Dataset):
    def __init__(self, dataset):
        self.arrays = {
            name: {dataset.time_period: column.to_numpy()}
            for table in dataset.tables
            for name, column in table.items()
        }

    def load_dataset(self):
        return self.arrays


def _two_claims():
    claim = ("ENGLAND", "QUALIFYING", "2025-07-21", 600, 400, None, None)
    return _situation(claim, claim)


def _claim_simulation(route, second):
    claims = ["QUALIFYING", second]
    if route == "situation":
        situation = _two_claims()
        situation["benunits"]["family1"][CLAIM] = {"2025": second}
        return Simulation(situation=situation)

    frame = _migration_frame()
    frame[f"{CLAIM}__2025"] = claims
    if route == "frame":
        return Simulation(dataset=frame)
    if route == "set_input":
        sim = Simulation(dataset=frame.drop(columns=f"{CLAIM}__2025"))
        sim.set_input(CLAIM, 2025, claims)
        return sim
    if route == "builder":
        builder = SimulationBuilder()
        builder.set_default_period("2025")
        inputs = {
            name.removesuffix("__2025"): column.tolist()
            for name, column in frame.items()
            if "_id__" not in name
        }
        return builder.build_from_dict(CountryTaxBenefitSystem(), inputs)

    dataset = _london_dataset(year=2025, count=2)
    for name, column in frame.items():
        if name.startswith("uc_migration_"):
            dataset.benunit[name.removesuffix("__2025")] = column
    if route == "multi":
        dataset = UKMultiYearDataset(datasets=[_london_dataset(count=2), dataset])
    elif route == "core":
        dataset = _CoreClaims(dataset)
    return Simulation(dataset=dataset)


@pytest.mark.parametrize("route", CLAIM_ROUTES)
@pytest.mark.parametrize("second", [np.nan, "false"])
def test_invalid_migration_claim_cannot_pay(route, second):
    try:
        sim = _claim_simulation(route, second)
    except (ValueError, SituationParsingError) as error:
        assert CLAIM in str(error) or "UCMigrationClaim" in str(error)
    else:
        np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [200, 0])


@pytest.mark.parametrize("route", CLAIM_ROUTES)
def test_migration_claim_decides_each_award(route):
    sim = _claim_simulation(route, "NOT_QUALIFYING")
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [200, 0])


@pytest.mark.parametrize("supplied", [True, False])
@pytest.mark.parametrize(
    "endpoint, expected",
    [(np.nan, [0, 0]), ("false", [0, 0]), (1, [0, 0, 200])],
)
def test_only_qualifying_axis_points_can_pay(supplied, endpoint, expected):
    situation = _two_claims()
    if not supplied:
        for family in situation["benunits"].values():
            del family[CLAIM]
    axis = dict(
        name=CLAIM, period="2025", index=1, min=0, max=endpoint, count=len(expected)
    )
    situation["axes"] = [[axis]]
    try:
        sim = Simulation(situation=situation)
    except (TypeError, ValueError, SituationParsingError):
        if endpoint == 1:
            raise
    else:
        np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07")[1::2], expected)


def test_situation_omitted_migration_claim_defaults_to_not_qualifying():
    situation = _two_claims()
    del situation["benunits"]["family1"][CLAIM]
    sim = Simulation(situation=situation)
    np.testing.assert_array_equal(
        sim.calculate(CLAIM, 2025), ["QUALIFYING", "NOT_QUALIFYING"]
    )
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [200, 0])


def test_migration_claim_indices_decide_each_award():
    frame = _migration_frame()
    frame[f"{CLAIM}__2025"] = [1, 0]
    sim = Simulation(dataset=frame)
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [200, 0])
    sim.set_input(CLAIM, 2025, [0, 1])
    np.testing.assert_array_equal(sim.calculate(ELEMENT, "2025-07"), [0, 200])


def test_empty_migration_frame_loads():
    sim = Simulation(dataset=_migration_frame().iloc[:0])
    assert sim.calculate(CLAIM, 2025).size == 0
    assert sim.calculate(ELEMENT, "2025-07").size == 0


def test_missing_take_up_flags_keep_uc_and_housing_benefit():
    frame = _migration_frame().assign(
        would_claim_uc__2025=[False, np.nan],
        claims_uc_at_legacy_closure__2025=False,
        universal_credit_pre_benefit_cap__2025=1_200,
        uc_benefit_cap_reduction_after_floor__2025=0,
        uc_deductions__2025=0,
        would_claim_housing_benefit__2025=[False, np.nan],
        housing_benefit_reported__2025=500,
        housing_benefit_pre_benefit_cap__2025=500,
        housing_benefit_benefit_cap_reduction__2025=0,
    )
    sim = Simulation(dataset=frame)
    np.testing.assert_array_equal(sim.calculate("universal_credit", 2025), [0, 1_200])
    np.testing.assert_array_equal(sim.calculate("housing_benefit", 2025), [0, 500])


def test_omitted_true_defaults_stay_true():
    sim = Simulation(dataset=_migration_frame())
    for name in (
        "cares_for_severely_disabled_person",
        "ebr_energy_bills_credit_eligible",
        "household_owns_tv",
        "tax_free_childcare_meets_uk_connection",
        "tax_free_childcare_uses_qualifying_provider",
        "would_claim_adult_dependants_grant",
        "would_claim_bursary_fund_16_to_19",
        "would_claim_care_to_learn",
        "would_claim_carers_allowance",
        "would_claim_child_benefit",
        "would_claim_childcare_grant",
        "would_claim_disabled_students_allowance",
        "would_claim_extended_childcare",
        "would_claim_marriage_allowance",
        "would_claim_parents_learning_allowance",
        "would_claim_pc",
        "would_claim_scp",
        "would_claim_targeted_childcare",
        "would_claim_tfc",
        "would_claim_travel_grant",
        "would_claim_uc",
        "would_claim_uc_at_legacy_closure",
        "would_claim_uc_childcare",
        "would_claim_uc_housing_costs_element",
        "would_claim_universal_childcare",
        "would_claim_wales_childcare_offer",
    ):
        period = "2025-07" if name == "ebr_energy_bills_credit_eligible" else "2025"
        np.testing.assert_array_equal(
            sim.calculate(name, period), [True, True], err_msg=name
        )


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


def _london_dataset(year=2024, count=1):
    ids = np.arange(1, count + 1)
    return UKSingleYearDataset(
        fiscal_year=year,
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
    )


@pytest.mark.parametrize("missing", [CLAIM, "uc_migration_total_legacy_amount"])
def test_projection_does_not_supply_a_missing_assessment(missing):
    facts = {CLAIM: "QUALIFYING", "uc_migration_total_legacy_amount": 600}
    base = _london_dataset()
    base.benunit[missing] = facts.pop(missing)
    extended = extend_single_year_dataset(base, parameters, end_year=2025)
    claim = extended[2025].benunit
    for name, value in facts.items():
        claim[name] = value
    claim["uc_migration_first_assessment_start"] = "2025-07-21"
    claim["uc_migration_indicative_amount"] = 400

    assert Simulation(dataset=extended).calculate(ELEMENT, "2025-07")[0] == 0
    assert missing not in claim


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
    claim[CLAIM] = "QUALIFYING"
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
            ("SCOTLAND", "QUALIFYING", "2025-03-31", 320, award, 500, deduction)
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
