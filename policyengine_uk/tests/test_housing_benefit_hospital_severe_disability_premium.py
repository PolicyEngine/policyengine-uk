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
    # Raw continuing-award premise; eligibility and the current award remain calculated.
    ordinary["people"]["person1"]["housing_benefit_reported"] = {YEAR: 5_200}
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
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_eligible"), [True]
        )
        assert _values(simulation, "claimant_or_partner_esa_income")[0] == 5_000
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [False],
        )
    for variable in (
        "working_age_benefits_premiums",
        "council_tax_reduction_premiums",
    ):
        np.testing.assert_allclose(
            _values(simulations[0], variable),
            _values(simulations[1], variable),
            rtol=0,
            atol=0.01,
        )

    # The premiums gain the one-rate hospital component (86.05 * 52) and the
    # couple's disability premium (64.00 * 52). Sch 3 para 12(b)(ii) gives the
    # latter for the partner aged 50, whose benefit stopped in hospital.
    # Nobody is named as the claimant, so the better choice counts. If the partner
    # with ESA claims, the couple has the support component and the enhanced
    # premium (50.35 + 31.40) with or without the stay, and no disability
    # premium (para 13(9)). That is more than £64.00.
    for variable, gain in (
        ("benefits_premiums", 4_474.60 + 3_328),
        ("housing_benefit_applicable_amount", 4_474.60),
    ):
        assert (
            _values(simulations[1], variable)[0] - _values(simulations[0], variable)[0]
        ) == pytest.approx(gain, abs=0.01), variable

    # The partner aged 70 claims and has no ESA award. The stay brings the
    # disability premium, and with it the support component ends (para 22(1)).
    for situation in (ordinary, hospital):
        situation["people"]["person1"]["is_housing_benefit_claimant"] = {YEAR: True}
    named = [
        _values(Simulation(situation=s), "housing_benefit_applicable_amount")[0]
        for s in (ordinary, hospital)
    ]
    assert named[1] - named[0] == pytest.approx(
        4_474.60 + (64.00 - 50.35) * 52, abs=0.01
    )


def test_deemed_carer_changes_hb_and_pensioner_ctr_but_not_the_shared_premium_or_pc():
    """The fact moves only HB's and pensioner CTR's couple hospital rules."""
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
        # rates; the counterfactual is not an actual carer award.
        for variable in (
            "pension_age_severe_disability_premium",
            "pension_age_benefits_premiums",
            "severe_disability_minimum_guarantee_addition",
        ):
            assert _values(simulation, variable)[0] == pytest.approx(8_949.20, abs=0.01)
    # SI 2012/2885 Sch 2 para 6(7)(d) and Part 4: a carer counted as paid for one
    # of the couple leaves the single rate, 86.05 * 52, not 172.10 * 52.
    assert _values(baseline, "council_tax_reduction_premiums")[0] == pytest.approx(
        8_949.20, abs=0.01
    )
    assert _values(hospital, "council_tax_reduction_premiums")[0] == pytest.approx(
        4_474.60, abs=0.01
    )
    for variable in (
        "housing_benefit_applicable_amount",
        "council_tax_reduction_applicable_amount",
    ):
        assert (
            _values(baseline, variable)[0] - _values(hospital, variable)[0]
        ) == pytest.approx(4_474.60, abs=0.01), variable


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


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
def test_working_age_couple_hospital_deeming_reaches_hb_applicable_amount(country):
    """GB Sch3/NI Sch4 paras14(5),20 item6: one annual premium in2026.

    One member has an actual qualifying receipt. The partner's covered
    disability award and attributable carer award ceased only under the
    hospital rules. These adjudicated facts do not change shared premiums.
    """
    ordinary = _couple_situation(country=country)
    # Raw continuing-award premise; eligibility and the current award remain calculated.
    ordinary["people"]["person1"]["housing_benefit_reported"] = {YEAR: 5_200}
    if country == "ENGLAND":
        # Preserve the existing continuing-ESA working-age regression facts.
        ordinary["people"]["person1"]["age"] = {YEAR: 70}
        ordinary["people"]["person2"].update(
            {
                "age": {YEAR: 50},
                "state_pension": {YEAR: 0},
                "esa_income_reported": {YEAR: 5_000},
                "esa_income_appointee_saving": {YEAR: True},
            }
        )
        for person in ordinary["people"].values():
            person["is_claimant_or_partner"] = {YEAR: True}
    else:
        # A naturally working-age NI couple needs no supplied route or roles.
        ordinary["people"]["person1"].update(
            {
                "age": {YEAR: 60},
                "state_pension": {YEAR: 0},
                "aa_category": {YEAR: "NONE"},
                "pip_dl_category": {YEAR: "STANDARD"},
            }
        )
        ordinary["people"]["person2"].update(
            {"age": {YEAR: 58}, "state_pension": {YEAR: 0}}
        )
    ordinary["benunits"]["benunit"]["would_claim_uc"] = {YEAR: False}
    # Para 13(9): no disability premium, so only the severe one can change.
    ordinary["benunits"]["benunit"][
        "housing_benefit_claimant_has_limited_capability_for_work"
    ] = {YEAR: True}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][HOSPITAL_FLAGS[1]] = {YEAR: True}
    hospital["people"]["person2"][DEEMED_CARER_FACT] = {YEAR: True}
    baseline = Simulation(situation=ordinary)
    assessed = Simulation(situation=hospital)

    for simulation in (baseline, assessed):
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_eligible"), [True]
        )
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [False],
        )
        np.testing.assert_array_equal(_values(simulation, "is_couple"), [True])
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
            _values(simulation, "has_non_dependant_for_severe_disability_premium"),
            [False],
        )
        assert _values(simulation, "severe_disability_premium")[0] == 0
        if country == "ENGLAND":
            assert _values(simulation, "claimant_or_partner_esa_income")[0] == 5_000

    for variable in (
        "working_age_benefits_premiums",
        "council_tax_reduction_premiums",
    ):
        np.testing.assert_allclose(
            _values(baseline, variable),
            _values(assessed, variable),
            rtol=0,
            atol=0.01,
        )
    assert _values(baseline, "housing_benefit_severe_disability_premium")[0] == 0
    # Each/both hospital deeming limbs give one rate, not two:86.05*52.
    assert _values(assessed, "housing_benefit_severe_disability_premium")[0] == (
        pytest.approx(4_474.60, abs=0.01)
    )
    for variable in ("benefits_premiums", "housing_benefit_applicable_amount"):
        assert (
            _values(assessed, variable)[0] - _values(baseline, variable)[0]
        ) == pytest.approx(4_474.60, abs=0.01), variable


def _working_age_situation(country="ENGLAND", year=YEAR):
    """Declared working-age couple with one actual daily-living PIP receipt.

    The claimant has limited capability for work, so Sch 3 para 13(9) (NI Sch 4
    para 13(9)) gives no disability premium. These tests check the severe
    disability premium alone.
    """
    people = {
        "person1": {
            "age": {year: 60},
            "pip_dl_category": {year: "STANDARD"},
            "housing_benefit_reported": {year: 5_200},
            "is_liable_for_household_rent": {year: True},
        },
        "person2": {"age": {year: 58}},
    }
    return {
        "people": people,
        "benunits": {
            "benunit": {
                "members": list(people),
                "would_claim_uc": {year: False},
                "housing_benefit_claimant_has_limited_capability_for_work": {
                    year: True
                },
            }
        },
        "households": {
            "household": {
                "members": list(people),
                "country": {year: country},
                "region": {
                    year: "NORTHERN_IRELAND"
                    if country == "NORTHERN_IRELAND"
                    else "NORTH_WEST"
                },
                "tenure_type": {year: "RENT_FROM_COUNCIL"},
                "num_bedrooms": {year: 1},
                "rent": {year: 6_240},
                "council_tax": {year: 2_000},
            }
        },
    }


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "actual, hospital, carers, expected",
    [
        ((True, False), (None, None), (False, False), 0),
        ((True, False), (None, 1), (False, False), 4_474.60),
        ((False, False), (1, 1), (False, False), 4_474.60),
        ((True, False), (None, 0), (False, False), 4_474.60),
        ((False, False), (0, 0), (False, False), 4_474.60),
        ((True, True), (None, None), (False, False), 8_949.20),
        ((True, True), (1, 1), (False, False), 8_949.20),
        ((True, True), (None, None), (True, False), 4_474.60),
        ((True, True), (None, None), (True, True), 0),
    ],
    ids=[
        "default-no-deeming",
        "one-modern-deemed",
        "both-modern-deemed",
        "one-aa-dla-deemed",
        "both-aa-dla-deemed",
        "both-actually-paid",
        "redundant-hospital-facts-actual-still-paid",
        "one-attributed-deemed-carer",
        "two-attributed-deemed-carers",
    ],
)
def test_working_age_hospital_rates_keep_actual_and_deemed_heads_separate(
    country, actual, hospital, carers, expected
):
    """GB Schedule 3 / NI Schedule 4 item 6: one, two or no statutory rates."""
    ordinary = _working_age_situation(country)
    for index, name in enumerate(("person1", "person2")):
        ordinary["people"][name]["pip_dl_category"] = {
            YEAR: "STANDARD" if actual[index] else "NONE"
        }
    assessed_facts = copy.deepcopy(ordinary)
    for index, name in enumerate(("person1", "person2")):
        if hospital[index] is not None:
            assessed_facts["people"][name][HOSPITAL_FLAGS[hospital[index]]] = {
                YEAR: True
            }
        if carers[index]:
            assessed_facts["people"][name][DEEMED_CARER_FACT] = {YEAR: True}
    baseline = Simulation(situation=ordinary)
    assessed = Simulation(situation=assessed_facts)
    for simulation in (baseline, assessed):
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_eligible"), [True]
        )
        np.testing.assert_array_equal(
            _values(simulation, "housing_benefit_pension_age_regulations_apply"),
            [False],
        )
        np.testing.assert_array_equal(_values(simulation, "is_couple"), [True])
        np.testing.assert_array_equal(
            _values(
                simulation, "receives_severe_disability_premium_qualifying_benefit"
            ),
            list(actual),
        )
        np.testing.assert_array_equal(
            _values(simulation, "is_cared_for_by_carer_benefit_recipient"),
            [False, False],
        )
        np.testing.assert_array_equal(
            _values(simulation, "has_non_dependant_for_severe_disability_premium"),
            [False],
        )
        paid = _values(simulation, "pip_dl")
        assert all(paid[i] > 0 for i in range(2) if actual[i])
        assert all(paid[i] == 0 for i in range(2) if not actual[i])
    shared = 8_949.20 if all(actual) else 0
    assert _values(assessed, "severe_disability_premium")[0] == pytest.approx(
        shared, abs=0.01
    )
    assert _values(assessed, "housing_benefit_severe_disability_premium")[0] == (
        pytest.approx(expected, abs=0.01)
    )
    for variable in (
        "severe_disability_premium",
        "working_age_benefits_premiums",
        "council_tax_reduction_premiums",
        "income_support",
        "pension_credit",
    ):
        np.testing.assert_array_equal(
            _values(baseline, variable), _values(assessed, variable)
        )
    for variable in ("benefits_premiums", "housing_benefit_applicable_amount"):
        assert (
            _values(assessed, variable)[0] - _values(baseline, variable)[0]
        ) == pytest.approx(expected - shared, abs=0.01), f"{country}:{variable}"


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("actual_receipt", [False, True])
def test_working_age_singleton_never_uses_the_couple_hospital_head(
    country, actual_receipt
):
    situation = _working_age_situation(country)
    del situation["people"]["person2"]
    situation["benunits"]["benunit"]["members"] = ["person1"]
    situation["households"]["household"]["members"] = ["person1"]
    situation["people"]["person1"]["pip_dl_category"] = {
        YEAR: "STANDARD" if actual_receipt else "NONE"
    }
    situation["people"]["person1"][HOSPITAL_FLAGS[1]] = {YEAR: True}
    simulation = Simulation(situation=situation)
    np.testing.assert_array_equal(_values(simulation, "is_couple"), [False])
    expected = 4_474.60 if actual_receipt else 0
    assert _values(simulation, "housing_benefit_severe_disability_premium")[0] == (
        pytest.approx(expected, abs=0.01)
    )
    assert _values(simulation, "severe_disability_premium")[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("remaining_blocker", [False, True])
def test_working_age_resident_deeming_uses_the_claimants_household_rule(
    country, remaining_blocker
):
    situation = _working_age_situation(country)
    situation["people"]["person2"]["pip_dl_category"] = {YEAR: "STANDARD"}
    # This resident has their own pension-age benefit unit. The claimant
    # couple's working-age rule, not that resident's route, governs exclusion.
    situation["people"]["resident"] = {
        "age": {YEAR: 70},
        HOSPITAL_FLAGS[0]: {YEAR: True},
        DEEMED_CARER_FACT: {YEAR: True},
    }
    situation["benunits"]["resident_unit"] = {"members": ["resident"]}
    situation["households"]["household"]["members"].append("resident")
    if remaining_blocker:
        situation["people"]["other_adult"] = {"age": {YEAR: 40}}
        situation["benunits"]["other_unit"] = {"members": ["other_adult"]}
        situation["households"]["household"]["members"].append("other_adult")
    simulation = Simulation(situation=situation)
    assert _values(simulation, "housing_benefit_pension_age_regulations_apply")[0] == 0
    assert _values(simulation, "housing_benefit_pension_age_regulations_apply")[1] == 1
    assert _values(simulation, "has_non_dependant_for_severe_disability_premium")[0]
    assert _values(simulation, "severe_disability_premium")[0] == 0
    expected = 0 if remaining_blocker else 4_474.60
    assert _values(simulation, "housing_benefit_severe_disability_premium")[0] == (
        pytest.approx(expected, abs=0.01)
    )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
def test_a_childs_working_age_hospital_facts_cannot_qualify_the_parents(country):
    situation = _working_age_situation(country)
    situation["people"]["child"] = {
        "age": {YEAR: 10},
        HOSPITAL_FLAGS[0]: {YEAR: True},
        DEEMED_CARER_FACT: {YEAR: True},
    }
    situation["benunits"]["benunit"]["members"].append("child")
    situation["households"]["household"]["members"].append("child")
    simulation = Simulation(situation=situation)
    np.testing.assert_array_equal(
        _values(simulation, "is_claimant_or_partner"), [True, True, False]
    )
    assert _values(simulation, "housing_benefit_severe_disability_premium")[0] == 0


def test_unknown_country_keeps_its_existing_hospital_fallback():
    ordinary = _working_age_situation("UNKNOWN")
    ordinary["people"]["person2"]["pip_dl_category"] = {YEAR: "STANDARD"}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][HOSPITAL_FLAGS[1]] = {YEAR: True}
    hospital["people"]["person1"][DEEMED_CARER_FACT] = {YEAR: True}
    baseline = Simulation(situation=ordinary)
    assessed = Simulation(situation=hospital)
    np.testing.assert_array_equal(
        _values(assessed, "receives_severe_disability_premium_qualifying_benefit"),
        [True, True],
    )
    for variable in (
        "housing_benefit_severe_disability_premium",
        "benefits_premiums",
        "housing_benefit_applicable_amount",
    ):
        np.testing.assert_array_equal(
            _values(baseline, variable), _values(assessed, variable)
        )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
def test_working_age_redundant_facts_preserve_a_supplied_shared_amount(country):
    ordinary = _working_age_situation(country)
    ordinary["people"]["person2"]["pip_dl_category"] = {YEAR: "STANDARD"}
    ordinary["benunits"]["benunit"]["severe_disability_premium"] = {YEAR: 1_234.50}
    hospital = copy.deepcopy(ordinary)
    for person in hospital["people"].values():
        person[HOSPITAL_FLAGS[1]] = {YEAR: True}
    baseline = Simulation(situation=ordinary)
    assessed = Simulation(situation=hospital)
    assert _values(assessed, "housing_benefit_severe_disability_premium")[0] == 1_234.50
    np.testing.assert_array_equal(
        _values(baseline, "benefits_premiums"),
        _values(assessed, "benefits_premiums"),
    )


def test_mixed_working_age_and_pension_claims_keep_their_own_assessments():
    gb = _working_age_situation()
    gb["people"]["person2"][HOSPITAL_FLAGS[1]] = {YEAR: True}
    ni = _working_age_situation("NORTHERN_IRELAND")
    ni["people"]["person2"][HOSPITAL_FLAGS[0]] = {YEAR: True}
    actual = _working_age_situation()
    actual["people"]["person2"]["pip_dl_category"] = {YEAR: "STANDARD"}
    for person in actual["people"].values():
        person[HOSPITAL_FLAGS[1]] = {YEAR: True}
    situations = [
        gb,
        ni,
        actual,
        _couple_situation(HOSPITAL_FLAGS[1]),
        _couple_situation(HOSPITAL_FLAGS[1], "NORTHERN_IRELAND"),
    ]
    # Every family has the same declared council-tenancy liability in batch and alone.
    # Native supplied Boolean arrays otherwise default omitted PA people to false.
    for situation in situations:
        situation["people"]["person1"]["is_liable_for_household_rent"] = {YEAR: True}
    batch = Simulation(situation=_combine_claims(situations))
    np.testing.assert_array_equal(
        _values(batch, "housing_benefit_eligible"), [True] * 5
    )
    np.testing.assert_array_equal(
        _values(batch, "housing_benefit_pension_age_regulations_apply"),
        [False, False, False, True, True],
    )
    np.testing.assert_allclose(
        _values(batch, "housing_benefit_severe_disability_premium"),
        [4_474.60, 4_474.60, 8_949.20, 4_474.60, 0],
        rtol=0,
        atol=0.01,
    )
    for index, situation in enumerate(situations):
        alone = Simulation(situation=situation)
        np.testing.assert_array_equal(
            _values(alone, "housing_benefit_eligible"), [True]
        )
        for variable in (
            "housing_benefit_severe_disability_premium",
            "benefits_premiums",
            "housing_benefit_applicable_amount",
            "working_age_benefits_premiums",
            "council_tax_reduction_premiums",
        ):
            assert _values(batch, variable)[index] == pytest.approx(
                _values(alone, variable)[0], abs=0.01
            ), f"{index}:{variable}"


def test_hospital_coverage_raw_dates_and_processed_annual_boundaries():
    """Pre-2015 January snapshots retain raw dates; 2015+ uses 30 April."""
    from pathlib import Path

    import policyengine_uk
    from policyengine_core.parameters import ParameterNode

    from policyengine_uk import CountryTaxBenefitSystem

    raw = ParameterNode(
        directory_path=str(Path(policyengine_uk.__file__).parent / "parameters")
    ).gov.dwp.housing_benefit.hospital_severe_disability_premium
    system = CountryTaxBenefitSystem()
    cases = (
        ("great_britain", "ordinary", "2006-03-05", "2006-03-06", 2006, 2007),
        ("northern_ireland", "ordinary", "2006-11-19", "2006-11-20", 2006, 2007),
        # SI2013/388 already supplied the hospital condition at 1 Jan2014;
        # do not cite the extra April2014 wording as operative at that date.
        ("great_britain", "modern_disability", "2013-04-07", "2013-04-08", 2013, 2014),
        (
            "northern_ireland",
            "modern_disability",
            "2016-06-19",
            "2016-06-20",
            2016,
            2017,
        ),
    )
    for area, limb, before, start, earlier_year, covered_year in cases:
        leaf = getattr(getattr(raw, area), limb)
        assert leaf(before) is False
        assert leaf(start) is True
        for year, expected in ((earlier_year, False), (covered_year, True)):
            processed = system.get_parameters_at_instant(
                str(year)
            ).gov.dwp.housing_benefit.hospital_severe_disability_premium
            observed = getattr(getattr(processed, area), limb)
            assert type(observed) is bool
            assert observed is expected


def test_working_age_hospital_premium_reaches_a_natural_2025_paid_award_delta():
    """GB reg71: 65% * (82.90 * 52) = 2802.02 while both awards stay on the taper."""
    year = 2025
    ordinary = _working_age_situation(year=year)
    ordinary["people"]["person1"].update(
        {
            "private_pension_income": {year: 30_000},
            "housing_benefit_reported": {year: 5_200},
        }
    )
    ordinary["benunits"]["benunit"]["claims_all_entitled_benefits"] = {year: False}
    ordinary["households"]["household"]["rent"] = {year: 20_000}
    hospital = copy.deepcopy(ordinary)
    hospital["people"]["person2"][HOSPITAL_FLAGS[1]] = {year: True}
    baseline = Simulation(situation=ordinary)
    assessed = Simulation(situation=hospital)

    def value(simulation, variable):
        return np.asarray(simulation.calculate(variable, year))

    for simulation in (baseline, assessed):
        np.testing.assert_array_equal(
            value(simulation, "housing_benefit_pension_age_regulations_apply"),
            [False],
        )
        np.testing.assert_array_equal(
            value(simulation, "receives_severe_disability_premium_qualifying_benefit"),
            [True, False],
        )
        np.testing.assert_array_equal(
            value(simulation, "is_cared_for_by_carer_benefit_recipient"),
            [False, False],
        )
        for variable in ("housing_benefit_eligible", "would_claim_housing_benefit"):
            np.testing.assert_array_equal(value(simulation, variable), [True])
        np.testing.assert_array_equal(
            value(simulation, "housing_benefit_on_passporting_benefit"), [False]
        )
        assert value(simulation, "housing_benefit_reported").sum() == 5_200
        assert value(simulation, "pip_dl")[0] > 0
        assert value(simulation, "housing_benefit_eligible_rent")[0] == 20_000
        for variable in (
            "housing_benefit_non_dep_deductions",
            "housing_benefit_meals_deduction",
            "housing_benefit_benefit_cap_reduction",
        ):
            assert value(simulation, variable)[0] == 0
        np.testing.assert_array_equal(value(simulation, "LHA_eligible"), [False])
        income = value(simulation, "housing_benefit_applicable_income")[0]
        amount = value(simulation, "housing_benefit_applicable_amount")[0]
        award = value(simulation, "housing_benefit")[0]
        assert income > amount > 0
        assert 26 < award < 20_000  # Safely above the weekly payment minimum.
        assert value(simulation, "housing_benefit_pre_benefit_cap")[0] == award
    for variable in (
        "income_tax",
        "national_insurance",
        "housing_benefit_applicable_income",
        "severe_disability_premium",
        "working_age_benefits_premiums",
        "council_tax_reduction_premiums",
    ):
        np.testing.assert_array_equal(
            value(baseline, variable), value(assessed, variable)
        )
    assert value(baseline, "housing_benefit_severe_disability_premium")[0] == 0
    assert value(assessed, "housing_benefit_severe_disability_premium")[0] == (
        pytest.approx(4_310.80, abs=0.01)
    )
    assert (
        value(assessed, "housing_benefit_applicable_amount")[0]
        - value(baseline, "housing_benefit_applicable_amount")[0]
    ) == pytest.approx(4_310.80, abs=0.01)
    assert (
        value(assessed, "housing_benefit")[0] - value(baseline, "housing_benefit")[0]
    ) == pytest.approx(2_802.02, abs=0.01)


def _hospital_couple_award(earner, pension, year=2025):
    """A council tenant couple who both qualify only through a hospital stay.

    The claimant, person2, has the pension and limited capability for work, so
    Sch 3 para 13(9) gives no disability premium. person1 earns.
    """
    situation = _working_age_situation(year=year)
    situation["people"]["person1"].pop("pip_dl_category")
    situation["people"]["person1"].update(
        {name: {year: value} for name, value in earner.items()}
    )
    situation["people"]["person2"]["private_pension_income"] = {year: pension}
    for person in situation["people"].values():
        person[HOSPITAL_FLAGS[1]] = {year: True}
    situation["benunits"]["benunit"]["claims_all_entitled_benefits"] = {year: False}
    situation["households"]["household"]["rent"] = {year: 20_800}
    simulation = Simulation(situation=situation)

    def value(variable):
        return np.asarray(simulation.calculate(variable, year))[0]

    assert not value("housing_benefit_pension_age_regulations_apply")
    assert not value("housing_benefit_on_passporting_benefit")
    assert value("disability_premium") == 0
    assert value("housing_benefit_hospital_disability_premium") == 0
    assert value("severe_disability_premium") == 0
    # (144.65 couple + 82.90 premium) * 52.
    assert value("housing_benefit_applicable_amount") == pytest.approx(
        11_832.60, abs=0.01
    )
    return value


def test_working_age_hospital_premium_raises_the_earnings_disregard_in_the_award():
    """SI 2006/213 Sch 4 para 3(1)-(2): £20 a week off earnings, not £10.

    Income: 12,000 earnings - 20 * 52 + 6,000 pension = 16,960.
    Award: 20,800 rent - 65% * (16,960 - 11,832.60) = 17,467.19.
    A £10 disregard would give 17,129.19, which is £6.50 a week less.
    Both incomes are below the personal allowance and the earnings are below
    the primary threshold, so there is no tax or National Insurance. The
    earner works 15 hours, so Sch 4 para 17 adds no further disregard.
    """
    value = _hospital_couple_award(
        {"employment_income": 12_000, "weekly_hours": 15}, pension=6_000
    )
    for variable, expected in {
        "housing_benefit_severe_disability_premium": 4_310.80,
        "housing_benefit_net_earnings": 12_000,
        "housing_benefit_applicable_income_disregard": 1_040,
        "housing_benefit_applicable_income": 16_960,
        "housing_benefit": 17_467.19,
    }.items():
        assert value(variable) == pytest.approx(expected, abs=0.01), variable


@pytest.mark.parametrize(
    "profit, disregard, award",
    [
        # £30 a week covers £20 but not £20 + £17.10, so £20 comes off:
        # 20,800 - 65% * (12,000 + 1,560 - 1,040 - 11,832.60) = 20,353.19.
        # With £10 off, £30 covered £10 + £17.10 and the award was 20,593.17.
        (1_560, 1_040, 20_353.19),
        # £40 a week covers both, so £37.10 comes off:
        # 20,800 - 65% * (12,000 + 2,080 - 1,929.20 - 11,832.60) = 20,593.17.
        (2_080, 1_929.20, 20_593.17),
    ],
    ids=["too-low-for-the-hours-disregard", "covers-the-hours-disregard"],
)
def test_low_earnings_can_lose_the_hours_disregard_to_the_higher_standard_one(
    profit, disregard, award
):
    """Sch 4 para 17(3): the £17.10 needs earnings that cover both amounts."""
    value = _hospital_couple_award(
        {"self_employment_income": profit, "weekly_hours": 30}, pension=12_000
    )
    assert value("housing_benefit_net_earnings") == pytest.approx(profit, abs=0.01)
    assert value("housing_benefit_applicable_income_disregard") == pytest.approx(
        disregard, abs=0.01
    )
    assert value("housing_benefit") == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize(
    "earner, pension, patient, limited_capability, activity_group, award",
    [
        # No disability benefit stopped, £10 disregard:
        # 10,400 - 65% * (12,000 - 520 + 6,000 - 7,521.80) = 3,927.17.
        ("employee", 6_000, False, False, False, 3_927.17),
        # PIP stopped, premium 61.65 * 52 = 3,205.80 and £20 disregard:
        # 10,400 - 65% * (12,000 - 1,040 + 6,000 - 10,727.60) = 6,348.94.
        ("employee", 6_000, True, False, False, 6_348.94),
        # Para 13(9): person2 claims and has limited capability for work, so
        # there is no premium. That input alone doesn't give the £20 disregard:
        # 10,400 - 65% * (12,000 - 520 + 6,000 - 7,521.80) = 3,927.17.
        ("employee", 6_000, True, True, False, 3_927.17),
        # The same claimant is entered as qualifying for the £20 disregard, as a
        # member of the work-related activity group (para 3(2)):
        # 10,400 - 65% * (12,000 - 1,040 + 6,000 - 7,521.80) = 4,265.17.
        ("employee", 6_000, True, True, True, 4_265.17),
        # £30 a week covers £10 + £17.10:
        # 10,400 - 65% * (1,560 - 1,409.20 + 12,000 - 7,521.80) = 7,391.15.
        ("low-earner", 12_000, False, False, False, 7_391.15),
        # £30 a week does not cover £20 + £17.10, but the premium is worth more:
        # 10,400 - 65% * (1,560 - 1,040 + 12,000 - 10,727.60) = 9,234.94.
        ("low-earner", 12_000, True, False, False, 9_234.94),
    ],
)
def test_hospital_disability_premium_in_the_award(
    earner, pension, patient, limited_capability, activity_group, award
):
    """SI 2006/213 Sch 3 paras 12(b)(ii), 13(1)(a)(iiia) and 13(9).

    A council tenant couple. person1 earns; person2 has a private pension and,
    where they are the patient, standard rate PIP that stopped in hospital.
    person1 claims, except in the para 13(9) cases. The couple's allowance is
    144.65 * 52 = 7,521.80. All incomes are below the personal allowance and
    the primary threshold.

    In the para 13(9) cases person2 has National Insurance credits for limited
    capability for work and no Employment and Support Allowance. A member of the
    work-related activity group (regulation 2(1)) gets the £20 disregard under
    Sch 4 para 3(2). The model doesn't work out who is in that group: it takes
    housing_benefit_special_earnings_disregard_eligible as an input.
    """
    year = 2025
    situation = _working_age_situation(year=year)
    person1, person2 = situation["people"].values()
    person1.pop("pip_dl_category")
    person1.update(
        {
            "employee": {
                "employment_income": {year: 12_000},
                "weekly_hours": {year: 15},
            },
            "low-earner": {
                "self_employment_income": {year: 1_560},
                "weekly_hours": {year: 30},
            },
        }[earner]
    )
    person2["private_pension_income"] = {year: pension}
    person2[HOSPITAL_FLAGS[1]] = {year: patient}
    situation["benunits"]["benunit"].update(
        {
            "claims_all_entitled_benefits": {year: False},
            "housing_benefit_claimant_has_limited_capability_for_work": {
                year: limited_capability
            },
        }
    )
    if activity_group:
        situation["benunits"]["benunit"][
            "housing_benefit_special_earnings_disregard_eligible"
        ] = {year: True}
    situation["households"]["household"]["rent"] = {year: 10_400}
    simulation = Simulation(situation=situation)

    def value(variable):
        return np.asarray(simulation.calculate(variable, year))[0]

    premium = 3_205.80 if patient and not limited_capability else 0
    assert value("housing_benefit_hospital_disability_premium") == pytest.approx(
        premium, abs=0.01
    )
    assert value("housing_benefit_applicable_amount") == pytest.approx(
        7_521.80 + premium, abs=0.01
    )
    # Other schemes read these, which the hospital stay leaves alone.
    assert value("disability_premium") == 0
    assert value("working_age_benefits_premiums") == 0
    assert value("housing_benefit") == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("flag", HOSPITAL_FLAGS[:2])
@pytest.mark.parametrize(
    "first_awarded, premium, award",
    # The first two awards worked out above.
    [(True, 0, 3_927.17), (False, 3_205.80, 6_348.94)],
)
def test_a_first_award_in_hospital_leaves_the_housing_benefit_award_alone(
    flag, first_awarded, premium, award
):
    """Sch 3 para 13(1)(a)(iii) and (iiia): "was in receipt of" the benefit."""
    year = 2025
    situation = _working_age_situation(year=year)
    person1, person2 = situation["people"].values()
    person1.pop("pip_dl_category")
    person1.update({"employment_income": {year: 12_000}, "weekly_hours": {year: 15}})
    person2.update(
        {
            "private_pension_income": {year: 6_000},
            flag: {year: True},
            "disability_benefit_first_awarded_during_hospital_stay": {
                year: first_awarded
            },
        }
    )
    situation["benunits"]["benunit"].update(
        {
            "claims_all_entitled_benefits": {year: False},
            "housing_benefit_claimant_has_limited_capability_for_work": {year: False},
        }
    )
    situation["households"]["household"]["rent"] = {year: 10_400}
    simulation = Simulation(situation=situation)
    for variable, expected in {
        "housing_benefit_hospital_disability_premium": premium,
        "housing_benefit_applicable_amount": 7_521.80 + premium,
        "housing_benefit": award,
    }.items():
        value = np.asarray(simulation.calculate(variable, year))[0]
        assert value == pytest.approx(expected, abs=0.01), variable


@pytest.mark.parametrize("year", [2004, 2007, 2014])
@pytest.mark.parametrize("premium", [0, 100])
@pytest.mark.parametrize("limited_capability", [False, True])
def test_years_before_the_premium_rates_still_answer_from_supplied_premiums(
    year, premium, limited_capability
):
    """A claimant with limited capability for work has no disability premium
    (Sch 3 para 13(9)), so one that is entered brings no disregard."""
    situation = _working_age_situation(year=year)
    situation["people"]["person1"].pop("pip_dl_category")
    for person in situation["people"].values():
        person["is_claimant_or_partner"] = {year: True}
        person["is_blind"] = {year: False}
        for benefit in (
            "sda",
            "attendance_allowance",
            "dla_sc",
            "dla_m",
            "pip_dl",
            "pip_m",
            "child_disability_payment",
            "adult_disability_payment",
            "armed_forces_independence_payment",
        ):
            person[benefit] = {year: 0}
    situation["benunits"]["benunit"].update(
        {
            "housing_benefit_pension_age_regulations_apply": {year: False},
            "housing_benefit_claimant_has_limited_capability_for_work": {
                year: limited_capability
            },
            "disability_premium": {year: premium},
            "severe_disability_premium": {year: 0},
            "carer_premium": {year: 0},
            "working_tax_credit": {year: 0},
            "WTC_disabled_element": {year: 0},
            "WTC_severely_disabled_element": {year: 0},
        }
    )
    eligible = Simulation(situation=situation).calculate(
        "housing_benefit_special_earnings_disregard_eligible", year
    )
    assert bool(np.asarray(eligible)[0]) == (premium > 0 and not limited_capability)


@pytest.mark.parametrize(
    "country,flag_index,year,covered",
    [
        ("ENGLAND", 0, 2006, False),
        ("ENGLAND", 0, 2007, True),
        ("NORTHERN_IRELAND", 0, 2006, False),
        ("NORTHERN_IRELAND", 0, 2007, True),
        ("ENGLAND", 1, 2013, False),
        ("ENGLAND", 1, 2014, True),
        ("NORTHERN_IRELAND", 1, 2016, False),
        ("NORTHERN_IRELAND", 1, 2017, True),
    ],
)
def test_hospital_coverage_boundaries_and_supported_native_working_age_route(
    country, flag_index, year, covered
):
    """Check every canonical date boundary; exercise HB at supported native dates.

    Natural 2006/07 routes cannot pass unrelated existing ESA parameter
    histories, and 2013/14 routes cannot pass existing Pension Credit history.
    Those cases assert the exact processed coverage; the separate raw-date
    test retains every statutory before/start boundary. They make no early
    full-HB outcome claim. NI2016/17 additionally exercises the native formula.
    """
    from policyengine_uk import CountryTaxBenefitSystem

    area = "northern_ireland" if country == "NORTHERN_IRELAND" else "great_britain"
    limb = "modern_disability" if flag_index else "ordinary"
    system = CountryTaxBenefitSystem()
    coverage = system.get_parameters_at_instant(
        str(year)
    ).gov.dwp.housing_benefit.hospital_severe_disability_premium
    assert getattr(getattr(coverage, area), limb) is covered
    if year < 2015:
        return
    situation = _working_age_situation(country, year)
    for person in situation["people"].values():
        person.pop("pip_dl_category", None)
        person[HOSPITAL_FLAGS[flag_index]] = {year: True}
    simulation = Simulation(situation=situation)

    def value(variable):
        return np.asarray(simulation.calculate(variable, year))

    np.testing.assert_array_equal(
        value("housing_benefit_pension_age_regulations_apply"), [False]
    )
    np.testing.assert_array_equal(value("is_couple"), [True])
    np.testing.assert_array_equal(
        value("receives_severe_disability_premium_qualifying_benefit"),
        [False, False],
    )
    assert value("severe_disability_premium")[0] == 0
    premium = value("housing_benefit_severe_disability_premium")[0]
    if covered:
        # This boundary test checks one rate against the independently stored
        # historical rate; the 2025/2026 tests pin the cash amounts separately.
        weekly = simulation.tax_benefit_system.parameters(
            str(year)
        ).gov.dwp.disability_premia.severe_single
        assert weekly > 0
        assert premium == pytest.approx(weekly * 52, abs=0.01)
    else:
        assert premium == 0
