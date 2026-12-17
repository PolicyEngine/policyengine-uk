"""GB pension-age HB hospital facts: routing and mixed-claim regressions.

SI2006/214 Sch3 paras6(2)(b),6(7),12(1)(b) supply the independent weekly
oracles:0,86.05 and172.10 in2026, multiplied by52 for annual premiums.
These tests use ordinary declared household facts rather than overriding
the HB regulation route, claimant roles or qualifying-benefit readers.
"""

import copy

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
HOSPITAL_FLAGS = (
    "would_receive_aa_or_dla_care_but_for_hospital_stay",
    "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
)


def _couple_situation(hospital_flag=None, country="ENGLAND"):
    people = {
        "person1": {
            "age": {YEAR: 80},
            "state_pension": {YEAR: 13_000},
            "aa_category": {YEAR: "HIGHER"},
        },
        "person2": {"age": {YEAR: 78}, "state_pension": {YEAR: 13_000}},
    }
    if hospital_flag is not None:
        people["person2"][hospital_flag] = {YEAR: True}
    return {
        "people": people,
        "benunits": {"benunit": {"members": list(people)}},
        "households": {
            "household": {
                "members": list(people),
                "country": {YEAR: country},
                "region": {
                    YEAR: "NORTHERN_IRELAND"
                    if country == "NORTHERN_IRELAND"
                    else "NORTH_WEST"
                },
                "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
                "rent": {YEAR: 6_240},
                "council_tax": {YEAR: 2_000},
            }
        },
    }


def _values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR))


@pytest.mark.parametrize("hospital_flag", HOSPITAL_FLAGS)
def test_existing_hospital_facts_add_one_hb_premium_on_the_natural_pension_age_route(
    hospital_flag,
):
    """The existing public metric must include the statutory single premium."""
    simulation = Simulation(situation=_couple_situation(hospital_flag))
    np.testing.assert_array_equal(
        _values(simulation, "housing_benefit_pension_age_regulations_apply"), [True]
    )
    np.testing.assert_array_equal(
        _values(simulation, "is_claimant_or_partner"), [True, True]
    )
    np.testing.assert_array_equal(_values(simulation, "is_couple"), [True])
    np.testing.assert_array_equal(
        _values(simulation, "receives_severe_disability_premium_qualifying_benefit"),
        [True, False],
    )
    np.testing.assert_array_equal(
        _values(simulation, "is_cared_for_by_carer_benefit_recipient"), [False, False]
    )
    np.testing.assert_array_equal(
        _values(simulation, "has_non_dependant_for_severe_disability_premium"),
        [False],
    )
    # Sch3 para12(1)(b)(i):86.05 weekly,52weeks; no carer premium is payable.
    assert _values(simulation, "benefits_premiums")[0] == pytest.approx(
        4_474.60, abs=0.01
    )


DEEMED_CARER_FACT = (
    "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
)


def _combine_claims(situations):
    """Put declared families in separate households without changing their facts."""
    combined = {"people": {}, "benunits": {}, "households": {}}
    for index, original in enumerate(situations):
        situation = copy.deepcopy(original)
        names = {name: f"claim{index}_{name}" for name in situation["people"]}
        combined["people"].update(
            {names[name]: person for name, person in situation["people"].items()}
        )
        for name, benunit in situation["benunits"].items():
            benunit["members"] = [names[member] for member in benunit["members"]]
            combined["benunits"][f"claim{index}_{name}"] = benunit
        for name, household in situation["households"].items():
            household["members"] = [names[member] for member in household["members"]]
            combined["households"][f"claim{index}_{name}"] = household
    return combined


def test_mixed_hb_claims_keep_their_own_premium_and_applicable_amount():
    """An ordinary claim, two hospital heads and NI keep independent assessments."""
    ordinary = _couple_situation()
    aa_hospital = _couple_situation(HOSPITAL_FLAGS[0])
    pip_hospital = _couple_situation(HOSPITAL_FLAGS[1])
    actual_pair = _couple_situation(HOSPITAL_FLAGS[0])
    actual_pair["people"]["person2"]["aa_category"] = {YEAR: "LOWER"}
    ni_hospital = _couple_situation(HOSPITAL_FLAGS[1], "NORTHERN_IRELAND")
    situations = [ordinary, aa_hospital, pip_hospital, actual_pair, ni_hospital]
    batch = Simulation(situation=_combine_claims(situations))
    np.testing.assert_array_equal(
        _values(batch, "housing_benefit_pension_age_regulations_apply"),
        [True, True, True, True, True],
    )
    np.testing.assert_array_equal(
        _values(batch, "housing_benefit_eligible"), [True] * 5
    )
    # Sch3 para12: no rate, one rate, one rate, two actual rates; NI is unchanged.
    np.testing.assert_allclose(
        _values(batch, "benefits_premiums"),
        [0, 4_474.60, 4_474.60, 8_949.20, 0],
        rtol=0,
        atol=0.01,
    )
    # The older-cohort couple allowance is383.35*52=19,934.20, before premiums.
    np.testing.assert_allclose(
        _values(batch, "housing_benefit_applicable_amount"),
        [19_934.20, 24_408.80, 24_408.80, 28_883.40, 19_934.20],
        rtol=0,
        atol=0.01,
    )
    for index, situation in enumerate(situations):
        alone = Simulation(situation=situation)
        for variable in (
            "benefits_premiums",
            "housing_benefit_applicable_amount",
            "severe_disability_minimum_guarantee_addition",
            "council_tax_reduction_premiums",
        ):
            assert _values(batch, variable)[index] == pytest.approx(
                _values(alone, variable)[0], abs=0.01
            )


def test_a_native_partner_esa_award_keeps_the_working_age_route():
    """Reg5 uses actual receipt, including a younger partner's continuing ESA."""
    ordinary = _couple_situation()
    ordinary["people"]["person1"]["age"] = {YEAR: 70}
    ordinary["people"]["person2"].update(
        {
            "age": {YEAR: 50},
            "state_pension": {YEAR: 0},
            "esa_income_reported": {YEAR: 5_000},
            # SI2025/1148 art3A(2): this supplied existing award survives closure.
            "esa_income_appointee_saving": {YEAR: True},
        }
    )
    # Declare the actual couple: the model's twenty-year age presumption alone
    # would otherwise read the younger member as the claimant's child.
    for person in ordinary["people"].values():
        person["is_claimant_or_partner"] = {YEAR: True}
    ordinary["benunits"]["benunit"]["would_claim_uc"] = {YEAR: False}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][HOSPITAL_FLAGS[1]] = {YEAR: True}
    hospital["people"]["person2"][DEEMED_CARER_FACT] = {YEAR: True}
    simulations = [
        Simulation(situation=ordinary),
        Simulation(situation=hospital),
    ]
    for simulation in simulations:
        assert _values(simulation, "claimant_or_partner_esa_income")[0] == 5_000
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [False],
        )
    for variable in (
        "benefits_premiums",
        "working_age_benefits_premiums",
        "housing_benefit_applicable_amount",
        "council_tax_reduction_premiums",
    ):
        np.testing.assert_allclose(
            _values(simulations[0], variable),
            _values(simulations[1], variable),
            rtol=0,
            atol=0.01,
        )


def test_deemed_carer_default_and_shared_pc_ctr_assessments_stay_separate():
    """The new assessed fact changes only HB's couple hospital rule."""
    ordinary = _couple_situation()
    ordinary["people"]["person2"]["aa_category"] = {YEAR: "LOWER"}
    with_fact = copy.deepcopy(ordinary)
    with_fact["people"]["person1"][DEEMED_CARER_FACT] = {YEAR: True}
    baseline = Simulation(situation=ordinary)
    hospital = Simulation(situation=with_fact)
    np.testing.assert_array_equal(_values(baseline, DEEMED_CARER_FACT), [False, False])
    np.testing.assert_array_equal(
        _values(hospital, "is_cared_for_by_carer_benefit_recipient"), [False, False]
    )
    assert _values(baseline, "benefits_premiums")[0] == pytest.approx(
        8_949.20, abs=0.01
    )
    assert _values(hospital, "benefits_premiums")[0] == pytest.approx(
        4_474.60, abs=0.01
    )
    for simulation in (baseline, hospital):
        # The existing shared premium and SPC actual-receipt head still pay two
        # rates; the new HB-only counterfactual is not an actual carer award.
        for variable in (
            "pension_age_severe_disability_premium",
            "pension_age_benefits_premiums",
            "severe_disability_minimum_guarantee_addition",
            "council_tax_reduction_premiums",
        ):
            assert _values(simulation, variable)[0] == pytest.approx(8_949.20, abs=0.01)
    assert (
        _values(baseline, "housing_benefit_applicable_amount")[0]
        - _values(hospital, "housing_benefit_applicable_amount")[0]
    ) == pytest.approx(4_474.60, abs=0.01)
    np.testing.assert_allclose(
        _values(baseline, "council_tax_reduction_applicable_amount"),
        _values(hospital, "council_tax_reduction_applicable_amount"),
        rtol=0,
        atol=0.01,
    )


def test_a_childs_hospital_and_carer_facts_cannot_change_the_parents_premium():
    """The deemed receipt and carer attribution belong to claimant or partner."""
    situation = _couple_situation()
    situation["people"]["person2"]["aa_category"] = {YEAR: "LOWER"}
    situation["people"]["person3"] = {
        "age": {YEAR: 12},
        HOSPITAL_FLAGS[0]: {YEAR: True},
        HOSPITAL_FLAGS[1]: {YEAR: True},
        DEEMED_CARER_FACT: {YEAR: True},
    }
    situation["benunits"]["benunit"]["members"].append("person3")
    situation["households"]["household"]["members"].append("person3")
    simulation = Simulation(situation=situation)
    np.testing.assert_array_equal(
        _values(simulation, "is_claimant_or_partner"), [True, True, False]
    )
    assert _values(simulation, "benefits_premiums")[0] == pytest.approx(
        8_949.20, abs=0.01
    )


@pytest.mark.parametrize("hospital_flag", HOSPITAL_FLAGS)
def test_hospital_deemed_resident_allows_one_premium_for_an_actual_qualifying_couple(
    hospital_flag,
):
    """Sch3 paras6(6)-(7) apply to the resident within the couple condition.

    Both claimants actually qualify. The complete para6(2)(b) condition succeeds
    only with the resident exception after hospital deeming, so para12(1)(b)(i)
    pays86.05 weekly, not the double rate. This is the independent primary-text
    inference recorded in the policy-1 disposition, not a production-derived
    expected amount.
    """
    situation = _couple_situation()
    situation["people"]["person2"]["aa_category"] = {YEAR: "LOWER"}
    situation["people"]["person3"] = {
        "age": {YEAR: 40},
        hospital_flag: {YEAR: True},
    }
    situation["benunits"]["benunit"]["members"].append("person3")
    situation["households"]["household"]["members"].append("person3")
    simulation = Simulation(situation=situation)
    np.testing.assert_array_equal(
        _values(simulation, "housing_benefit_pension_age_regulations_apply"), [True]
    )
    np.testing.assert_array_equal(
        _values(simulation, "is_claimant_or_partner"), [True, True, False]
    )
    np.testing.assert_array_equal(_values(simulation, "is_couple"), [True])
    np.testing.assert_array_equal(
        _values(simulation, "receives_severe_disability_premium_qualifying_benefit"),
        [True, True, False],
    )
    np.testing.assert_array_equal(
        _values(simulation, "is_cared_for_by_carer_benefit_recipient"),
        [False, False, False],
    )
    # The generic blocker and shared premium remain unchanged for other schemes.
    np.testing.assert_array_equal(
        _values(simulation, "has_non_dependant_for_severe_disability_premium"),
        [True],
    )
    assert _values(simulation, "pension_age_severe_disability_premium")[0] == 0
    assert _values(simulation, "benefits_premiums")[0] == pytest.approx(
        4_474.60, abs=0.01
    )


@pytest.mark.parametrize("hospital_flag", HOSPITAL_FLAGS)
def test_blind_partner_hospital_transition_preserves_an_unchanged_shared_rate_assessment(
    hospital_flag,
):
    """Actual single and hospital-capped couple heads each have one severe rate."""
    ordinary = _couple_situation()
    ordinary["people"]["person2"]["is_blind"] = {YEAR: True}
    ordinary["benunits"]["benunit"]["pension_age_severe_disability_premium"] = {
        YEAR: 123
    }
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][hospital_flag] = {YEAR: True}
    for situation in (ordinary, hospital):
        simulation = Simulation(situation=situation)
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [True],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_claimant_or_partner"), [True, True]
        )
        np.testing.assert_array_equal(
            _values(
                simulation, "receives_severe_disability_premium_qualifying_benefit"
            ),
            [True, False],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_cared_for_by_carer_benefit_recipient"),
            [False, False],
        )
        np.testing.assert_array_equal(_values(simulation, "is_blind"), [False, True])
        np.testing.assert_array_equal(
            _values(simulation, "has_non_dependant_for_severe_disability_premium"),
            [False],
        )
        np.testing.assert_array_equal(
            _values(simulation, DEEMED_CARER_FACT), [False, False]
        )
        assert _values(simulation, "severe_disability_premium")[0] == pytest.approx(
            4_474.60, abs=0.01
        )
        assert _values(simulation, "pension_age_severe_disability_premium")[0] == 123
        # The supplied assessment is123. Both heads still have one statutory
        # rate, so the hospital extension must preserve the exact assessment.
        assert _values(simulation, "benefits_premiums")[0] == pytest.approx(
            123, abs=0.01
        )


@pytest.mark.parametrize("hospital_flag", HOSPITAL_FLAGS)
def test_blind_partner_hospital_receipt_and_two_deemed_carers_remove_the_actual_single_rate(
    hospital_flag,
):
    """Deemed receipt ends para6(3) absence before both carers bar the couple."""
    ordinary = _couple_situation()
    ordinary["people"]["person2"]["is_blind"] = {YEAR: True}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][hospital_flag] = {YEAR: True}
    for person in hospital["people"].values():
        person[DEEMED_CARER_FACT] = {YEAR: True}
    simulations = [
        Simulation(situation=ordinary),
        Simulation(situation=hospital),
    ]
    for simulation in simulations:
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [True],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_claimant_or_partner"), [True, True]
        )
        np.testing.assert_array_equal(_values(simulation, "is_couple"), [True])
        np.testing.assert_array_equal(
            _values(
                simulation, "receives_severe_disability_premium_qualifying_benefit"
            ),
            [True, False],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_cared_for_by_carer_benefit_recipient"),
            [False, False],
        )
        np.testing.assert_array_equal(_values(simulation, "is_blind"), [False, True])
        np.testing.assert_array_equal(
            _values(simulation, "has_non_dependant_for_severe_disability_premium"),
            [False],
        )
        assert _values(simulation, "pension_age_severe_disability_premium")[
            0
        ] == pytest.approx(4_474.60, abs=0.01)
    np.testing.assert_array_equal(
        _values(simulations[0], DEEMED_CARER_FACT), [False, False]
    )
    np.testing.assert_array_equal(
        _values(simulations[1], DEEMED_CARER_FACT), [True, True]
    )
    assert _values(simulations[0], "benefits_premiums")[0] == pytest.approx(
        4_474.60, abs=0.01
    )
    # Para6(7) satisfies partner receipt, ending the6(3) absence. Both cared-for
    # members then fail6(2)(b)(iii); there is no single-head fallback.
    assert _values(simulations[1], "benefits_premiums")[0] == 0


def test_the_hospital_premium_reaches_a_natural_final_paid_housing_benefit_award():
    """A native no-PC assessment moves from zero HB to2613.52 annual HB.

     Gross pensions31200 less total tax1212 give income29988. HB(SPC) reg51
     withdraws65% above the applicable amount. The ordinary allowance is
    383.35*52=19934.20; the hospital addition86.05*52 gives24408.80.
     Hence max(6240-(29988-19934.20)*0.65,0)=0 and
    6240-(29988-24408.80)*0.65=2613.52. No financial intermediate is supplied.
    """
    ordinary = _couple_situation()
    for person in ordinary["people"].values():
        person["state_pension"] = {YEAR: 15_600}
    # This explicit take-up fact is the only additional award premise.
    ordinary["benunits"]["benunit"]["would_claim_housing_benefit"] = {YEAR: True}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][HOSPITAL_FLAGS[0]] = {YEAR: True}
    simulations = [
        Simulation(situation=ordinary),
        Simulation(situation=hospital),
    ]
    for simulation in simulations:
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [True],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_claimant_or_partner"), [True, True]
        )
        np.testing.assert_array_equal(
            _values(
                simulation, "receives_severe_disability_premium_qualifying_benefit"
            ),
            [True, False],
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_cared_for_by_carer_benefit_recipient"),
            [False, False],
        )
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_eligible"), [True]
        )
        np.testing.assert_array_equal(
            _values(simulation, "would_claim_housing_benefit"), [True]
        )
        assert _values(simulation, "income_tax").sum() == pytest.approx(1_212, abs=0.01)
        assert _values(simulation, "housing_benefit_applicable_income")[0] == (
            pytest.approx(29_988, abs=0.01)
        )
        for component in ("guarantee_credit", "savings_credit", "pension_credit"):
            assert _values(simulation, component)[0] == 0
        np.testing.assert_array_equal(
            _values(simulation, "in_receipt_of_guarantee_credit"), [False]
        )
        np.testing.assert_array_equal(
            _values(simulation, "in_receipt_of_savings_credit_only"), [False]
        )
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_on_passporting_benefit"), [False]
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_housing_benefit_benefit_cap_exempt"), [True]
        )
        assert _values(simulation, "housing_benefit_non_dep_deductions")[0] == 0
        assert _values(simulation, "housing_benefit_benefit_cap_reduction")[0] == 0
        assert _values(simulation, "housing_benefit_eligible_rent")[0] == 6_240
    np.testing.assert_allclose(
        [
            _values(simulation, "housing_benefit_applicable_amount")[0]
            for simulation in simulations
        ],
        [19_934.20, 24_408.80],
        rtol=0,
        atol=0.01,
    )
    np.testing.assert_allclose(
        [_values(simulation, "housing_benefit")[0] for simulation in simulations],
        [0, 2_613.52],
        rtol=0,
        atol=0.01,
    )
