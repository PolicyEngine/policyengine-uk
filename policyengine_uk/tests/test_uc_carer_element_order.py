"""Which partner a couple elect as the carer: never by listing order (#3339).

Partners who care for the same person have one carer benefit or Universal
Credit carer element between them. They choose who has it, so the model tries
each partner and keeps the choice that leaves the couple with more. A fixed
rule decides equal totals.
"""

from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils import couple_carer_award

COUPLE = {"is_claimant_or_partner": True, "is_parent": True}
CHILD = {"is_claimant_or_partner": False}


def in_every_order(people, variables, year=2026, region="NORTH_WEST", **options):
    """Each variable's results with ``people`` as entered, reversed, and with
    the children first: one household each, in one simulation. A person's
    variable gives a dictionary by name, and a family's the first family's
    number."""
    families = options.pop("families", {"family": list(people)})
    family = options.pop("family", {})
    home = options.pop("home", {})
    names = list(people)
    orders = [names, names[::-1], names[2:] + names[1::-1]]
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, order in enumerate(orders):
        for name in order:
            situation["people"][f"{name} {i}"] = {
                key: {year: value} for key, value in people[name].items()
            }
        for unit, members in families.items():
            situation["benunits"][f"{unit} {i}"] = {
                "members": [f"{name} {i}" for name in order if name in members],
                **{key: {year: value} for key, value in family.items()},
            }
        situation["households"][f"home {i}"] = {
            "members": [f"{name} {i}" for name in order],
            "region": {year: region},
            **{key: {year: value} for key, value in home.items()},
        }
    simulation = Simulation(situation=situation, **options)
    results = [{} for _ in orders]
    for variable in variables:
        entity = simulation.tax_benefit_system.variables[variable].entity.key
        values = np.asarray(simulation.calculate(variable, year)).reshape(3, -1)
        for order, row, result in zip(orders, values.tolist(), results):
            result[variable] = (
                dict(zip(order, row)) if entity == "person" else float(row[0])
            )
    return results


HOLDER = "uc_carer_element_included_for_claimant"
HOURS = "extended_childcare_entitlement"
# 30 hours a week for 38 weeks at 2026-27's £9.9467 an hour for a child of 2,
# and the 15 extended hours at £10.34 for a child of 3.
AGED_2 = 30 * 38 * 9.946667
AGED_3 = 15 * 38 * 10.34
SAME_PERSON = {"partners_care_for_same_severely_disabled_person": True}
WORKER = {"employment_income_before_lsr": 30_000, "hours_worked": 1_900}


def family(first, second, child_age=2, **both):
    carer = {"care_hours": 35, "would_claim_carers_allowance": False}
    return {
        "first": {"age": 35, **COUPLE, **carer, **both, **first},
        "second": {"age": 35, **COUPLE, **carer, **both, **second},
        "disabled": {"age": 8, **CHILD, "dla_sc_category": "HIGHER"},
        "toddler": {"age": child_age, **CHILD},
    }


def holders(result):
    return [name for name, holds in result[HOLDER].items() if holds]


@pytest.mark.parametrize("child_age, amount", [(2, AGED_2), (3, AGED_3)])
def test_partner_out_of_work_holds_it_so_the_family_gets_childcare(child_age, amount):
    people = family(WORKER, {}, child_age)
    for result in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(amount, abs=0.5)


@pytest.mark.parametrize(
    "first, second",
    [
        ({"hours_worked": 1_820}, {"hours_worked": 1_819}),
        ({"self_employment_income": 1}, {}),
        (
            {"employment_income_before_lsr": 9_001},
            {"employment_income_before_lsr": 9_000},
        ),
        ({}, {"self_employment_income": -500}),
        ({"is_benunit_head": False}, {"is_benunit_head": True}),
    ],
    ids=["hours", "any earnings", "earnings", "loss", "head"],
)
def test_whoever_works_less_holds_it_and_then_the_head(first, second):
    people = family(first, second)
    for result in in_every_order(people, [HOLDER], family=SAME_PERSON):
        assert holders(result) == ["second"]


@pytest.mark.parametrize(
    "region, child_age, childcare, amount",
    [
        ("NORTH_WEST", 2, HOURS, AGED_2),
        ("WALES", 3, "wales_childcare_offer", 7_003.50),
    ],
)
def test_the_partner_who_earns_too_little_holds_it_even_with_longer_hours(
    region, child_age, childcare, amount
):
    # Each partner must earn 16 x 12.71 x 52 = 10,574.72 or hold a benefit such
    # as this element. The employee does on fewer hours; the trader does not.
    people = family(
        {"employment_income_before_lsr": 11_000, "hours_worked": 860},
        {"self_employment_income": 9_000, "hours_worked": 1_500},
        child_age,
    )
    results = in_every_order(
        people, [HOLDER, childcare], region=region, family=SAME_PERSON
    )
    for result in results:
        assert holders(result) == ["second"]
        assert result[childcare] == pytest.approx(amount, abs=0.5)


def test_a_marginal_rise_in_pay_does_not_move_the_element():
    # The apprentice's lower minimum wage lets them meet the childcare work
    # condition on 10,000, so the family has the childcare while the other
    # holds the element. £1,000 more for the other must not take it away.
    people = family(
        {
            "employment_income_before_lsr": 10_000,
            "qualifies_for_apprentice_minimum_wage": True,
        },
        {"employment_income_before_lsr": 9_500},
    )
    results = in_every_order(
        people, [HOLDER, HOURS, "marginal_tax_rate"], family=SAME_PERSON
    )
    for result in results:
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_2, abs=0.5)
        # Only the Universal Credit taper.
        assert result["marginal_tax_rate"]["second"] == pytest.approx(0.55, abs=0.01)


@pytest.mark.parametrize(
    "child_age, holder, amount", [(3, "second", AGED_3), (5, "first", 0)]
)
def test_the_elder_holds_it_unless_that_costs_the_childcare(child_age, holder, amount):
    # No free childcare turns on the element once the youngest child is 5.
    people = family({**WORKER, "age": 36}, {}, child_age)
    for result in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(result) == [holder]
        assert result[HOURS] == pytest.approx(amount, abs=0.5)


def test_partners_caring_for_different_people_both_keep_it():
    people = family(WORKER, {})
    apart = {"partners_care_for_same_severely_disabled_person": False}
    for result in in_every_order(people, [HOLDER], family=apart):
        assert sorted(holders(result)) == ["first", "second"]


def test_one_limited_capability_element_leaves_the_worker_the_carer_element():
    # Both have limited capability and care for different people. The LCWRA
    # element goes to the one out of work, so the worker keeps the other.
    limited = {"uc_limited_capability_for_WRA": True}
    people = family(WORKER, {}, **limited)
    apart = {"partners_care_for_same_severely_disabled_person": False}
    for result in in_every_order(people, [HOLDER], family=apart):
        assert holders(result) == ["first"]


@pytest.mark.parametrize(
    "year, region",
    [
        (2015, "NORTH_EAST"),
        (2018, "LONDON"),
        (2021, "NORTHERN_IRELAND"),
        (2024, "WALES"),
        (2029, "SCOTLAND"),
    ],
)
def test_holder_and_award_are_the_same_across_years_and_nations(year, region):
    award = "universal_credit"
    results = in_every_order(
        family(WORKER, {}), [HOLDER, award], year, region, family=SAME_PERSON
    )
    assert all(holders(result) == ["second"] for result in results)
    assert [r[award] for r in results] == pytest.approx([results[0][award]] * 3)


def test_a_second_family_does_not_change_the_holder():
    people = {
        **family(WORKER, {}),
        "lodger": {"age": 35, "is_claimant_or_partner": True},
    }
    families = {
        "family": ["first", "second", "disabled", "toddler"],
        "lodgers": ["lodger"],
    }
    results = in_every_order(
        people, [HOLDER, HOURS], families=families, family=SAME_PERSON
    )
    for result in results:
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_2, abs=0.5)


def test_a_reform_to_the_element_leaves_the_holder_alone():
    reform = {
        "gov.dwp.universal_credit.elements.carer.amount": {"2026-01-01.2026-12-31": 0}
    }
    results = in_every_order(
        family(WORKER, {}), [HOLDER], family=SAME_PERSON, reform=reform
    )
    assert all(holders(result) == ["second"] for result in results)


def test_only_the_apprentice_meets_the_threshold_on_equal_pay():
    # Both earn £9,000. Only the apprentice earns enough independently,
    # so the other needs the element for childcare.
    pay = {"employment_income_before_lsr": 9_000}
    people = family(
        {
            **pay,
            "qualifies_for_apprentice_minimum_wage": True,
            "is_household_head": False,
        },
        {**pay, "is_household_head": True},
    )
    for name in ("disabled", "toddler"):
        people[name]["is_household_head"] = False
    for result in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_2, abs=0.5)


@pytest.mark.parametrize("region", ["NORTH_WEST", "WALES", "SCOTLAND"])
@pytest.mark.parametrize("limited", [False, True])
def test_the_element_follows_the_carer_benefit_for_the_same_person(region, limited):
    # SSCBA 1992 s. 70(7ZA) and (7ZC): one of the two may have the allowance or
    # the element for one disabled person, not each of them one. The apprentice
    # reports the benefit, so their partner can't hold the element, though that
    # would bring the childcare.
    people = family(
        {
            "employment_income_before_lsr": 8_000,
            "hours_worked": 900,
            "qualifies_for_apprentice_minimum_wage": True,
            "would_claim_carers_allowance": True,
            "carers_allowance_reported": 4_495.40,
            # With this they have the LCWRA element, and only that (reg. 29(4)).
            "uc_limited_capability_for_WRA": limited,
        },
        {},
    )
    entitled = "is_entitled_to_carer_benefit"
    results = in_every_order(
        people, [entitled, HOLDER, HOURS], region=region, family=SAME_PERSON
    )
    for result in results:
        assert result[entitled]["first"] and not result[entitled]["second"]
        assert holders(result) == ([] if limited else ["first"])
        assert result[HOURS] == 0


@pytest.mark.parametrize("year, holder", [(2015, ["second"]), (2016, [])])
def test_the_allowance_keeps_the_element_from_a_partner_from_2016(year, holder):
    # The rule began on 3 November 2015 (SI 2015/1754). The first has the
    # allowance and the LCWRA element. £150.39 x 12 = £1,804.68 in 2015-16.
    allowance = {
        "carers_allowance_reported": 3_229.20,
        "would_claim_carers_allowance": True,
        "uc_limited_capability_for_WRA": True,
    }
    people = family(allowance, {})
    names = [HOLDER, "uc_carer_element"]
    for result in in_every_order(people, names, year, family=SAME_PERSON):
        assert holders(result) == holder
        expected = 1_804.68 if holder else 0
        assert result["uc_carer_element"] == pytest.approx(expected, abs=0.02)


def test_the_limited_capability_element_leaves_the_carer_benefit_its_own():
    # Both have limited capability and care for one person. The LCWRA element
    # goes to the one without the allowance, so the other keeps the carer's.
    limited = {"uc_limited_capability_for_WRA": True}
    people = family({"would_claim_carers_allowance": True}, WORKER, **limited)
    for result in in_every_order(people, [HOLDER], family=SAME_PERSON):
        assert holders(result) == ["first"]


def test_two_who_would_claim_the_benefit_are_told_apart_by_their_work():
    # Both could have Carer's Allowance: pay of £9,000 is under the limit of
    # £204 a week. The one who earns nothing has it and the element.
    people = family(
        {"employment_income_before_lsr": 9_000, "hours_worked": 700},
        {},
        would_claim_carers_allowance=True,
    )
    entitled = "is_entitled_to_carer_benefit"
    for result in in_every_order(people, [entitled, HOLDER], family=SAME_PERSON):
        assert [name for name, has in result[entitled].items() if has] == ["second"]
        assert holders(result) == ["second"]


@pytest.mark.parametrize("other_pay", [9_000, 8_000, 7_999])
@pytest.mark.parametrize(
    "region, child_age, childcare, amount",
    [
        ("NORTH_WEST", 2, HOURS, AGED_2),
        ("WALES", 3, "wales_childcare_offer", 7_003.50),
    ],
)
def test_whoever_earns_enough_alone_leaves_the_element_to_the_other(
    other_pay, region, child_age, childcare, amount
):
    # The apprentice's £8,000 passes 16 x £8 x 52 = £6,656, their own minimum.
    # The other needs 16 x £12.71 x 52 = £10,574.72 or a benefit for caring.
    people = family(
        {
            "employment_income_before_lsr": 8_000,
            "qualifies_for_apprentice_minimum_wage": True,
        },
        {"employment_income_before_lsr": other_pay},
        child_age,
    )
    results = in_every_order(
        people, [HOLDER, childcare], region=region, family=SAME_PERSON
    )
    for result in results:
        assert holders(result) == ["second"]
        assert result[childcare] == pytest.approx(amount, abs=0.5)


@pytest.mark.parametrize("worker", [0, 1])
def test_pay_set_after_the_simulation_was_built_counts(worker):
    people = family({}, {})
    situation = {"people": {}, "benunits": {}, "households": {}}
    for name, facts in people.items():
        situation["people"][name] = {key: {2026: v} for key, v in facts.items()}
    situation["benunits"]["family"] = {
        "members": list(people),
        **{key: {2026: v} for key, v in SAME_PERSON.items()},
    }
    situation["households"]["home"] = {
        "members": list(people),
        "region": {2026: "NORTH_WEST"},
    }
    simulation = Simulation(situation=situation)
    pay = np.zeros(4)
    pay[worker] = 30_000
    simulation.set_input("employment_income", 2026, pay)
    assert np.flatnonzero(simulation.calculate(HOLDER, 2026)).tolist() == [1 - worker]
    childcare = simulation.calculate(HOURS, 2026)
    assert childcare[0] == pytest.approx(AGED_2, abs=0.5)
    # The worker's marginal rate is measured on higher pay, in a branch: tax,
    # National Insurance and none of the childcare.
    assert 0 <= simulation.calculate("marginal_tax_rate", 2026)[worker] < 1


def test_the_model_gives_the_allowance_to_the_one_who_can_have_the_element_too():
    # Either could have Carer's Allowance. The one with limited capability has
    # that element, and only that, so the allowance and the carer element are
    # for the other: £2,512.08, 12 x £209.34.
    people = family(
        {"uc_limited_capability_for_WRA": True}, {}, would_claim_carers_allowance=True
    )
    entitled, element = "is_entitled_to_carer_benefit", "uc_carer_element"
    results = in_every_order(people, [entitled, HOLDER, element], family=SAME_PERSON)
    for result in results:
        assert [name for name, has in result[entitled].items() if has] == ["second"]
        assert holders(result) == ["second"]
        assert result[element] == pytest.approx(2_512.08, abs=0.01)


EITHER = {"would_claim_carers_allowance": True}
# Over the allowance's limit of £204 a week, which the element does not have.
OVER_THE_LIMIT = {"employment_income_before_lsr": 12_000, "hours_worked": 900}
ENTITLED = "is_entitled_to_carer_benefit"


@pytest.mark.parametrize("region", ["NORTH_WEST", "WALES", "SCOTLAND"])
@pytest.mark.parametrize(
    "holder",
    [{"uc_limited_capability_for_WRA": True}, {"uc_is_ineligible_partner": True}],
)
def test_a_couple_can_give_up_the_benefit_for_the_element(region, holder):
    # Only the first could have the benefit, and they can't have the element.
    # Universal Credit falls by the whole of the benefit, so the couple elect
    # the worker, whose element adds 12 x £209.34. SSCBA 1992 s. 70(7ZA)(a),
    # (7ZC)(a) and (7A)(b).
    people = family({**EITHER, **holder}, OVER_THE_LIMIT, 6)
    names = [ENTITLED, HOLDER, "uc_carer_element", NET]
    elected = in_every_order(people, names, region=region, family=SAME_PERSON)
    people["first"]["carers_allowance_reported"] = 4_495.40
    reported = in_every_order(people, names, region=region, family=SAME_PERSON)
    for chosen, stays in zip(elected, reported):
        assert not any(chosen[ENTITLED].values())
        assert holders(chosen) == ["second"]
        assert chosen["uc_carer_element"] == pytest.approx(2_512.08, abs=0.01)
        assert stays[ENTITLED]["first"] and holders(stays) == []
        # The Scottish payment also brings a supplement.
        supplement = 608.40 if region == "SCOTLAND" else 0
        gain = chosen[NET] - stays[NET]
        assert gain == pytest.approx(2_512.08 - supplement, abs=0.02)


@pytest.mark.parametrize(
    "region, reported, stated_same, net",
    [
        ("NORTH_WEST", 0, None, 47_447.00),
        ("NORTH_WEST", 4_495.40, None, 47_447.00),
        ("NORTH_WEST", 4_495.40, True, 44_934.92),
        ("SCOTLAND", 0, None, 51_315.70),
        ("SCOTLAND", 4_495.40, None, 51_315.70),
        ("SCOTLAND", 0, True, 50_707.30),
    ],
)
def test_partners_who_may_care_for_two_people_can_have_one_each(
    region, reported, stated_same, net
):
    # The first has the benefit and the LCWRA element, and the second the carer
    # element: the law, if they care for two people. Only an input that says
    # they care for one person takes either away.
    limited = {**EITHER, "uc_limited_capability_for_WRA": True}
    people = family({**limited, "carers_allowance_reported": reported}, {}, 6)
    people["second"].update(OVER_THE_LIMIT)
    same = {} if stated_same is None else {SAME: stated_same}
    names = [ENTITLED, HOLDER, NET]
    for result in in_every_order(people, names, region=region, family=same):
        assert result[NET] == pytest.approx(net, abs=0.02)
        if stated_same is None:
            assert result[ENTITLED]["first"] and not result[ENTITLED]["second"]
            assert holders(result) == ["second"]


@pytest.mark.parametrize("ages", [(35, 35), (36, 35), (35, 36)])
def test_partners_who_may_care_for_two_people_still_choose_the_childcare(ages):
    people = family(WORKER, {})
    people["first"]["age"], people["second"]["age"] = ages
    for result in in_every_order(people, [HOLDER, HOURS]):
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_2, abs=0.5)


def test_no_one_gives_up_the_benefit_for_too_small_an_award():
    # The benefit is worth £4,495.40 and the element £2,512.08, but Universal
    # Credit falls by the whole of the benefit. So the couple give it up where
    # Universal Credit without either would be over £1,983.32.
    limited = {**EITHER, "uc_limited_capability_for_WRA": True}
    pays = range(60_000, 90_000, 500)
    homes = []
    for pay in pays:
        worker = {"employment_income_before_lsr": pay, "hours_worked": 1_900}
        homes.append(
            (list(family(limited, worker, 6).values()), {"region": "NORTH_WEST"})
        )
    neither = [([{**p, "care_hours": 0} for p in people], h) for people, h in homes]
    simulation = simulated(homes + neither, 2026)
    award = simulation.calculate("universal_credit", 2026)[len(pays) :]
    benefit = simulation.calculate("carers_allowance", 2026)[: 4 * len(pays) : 4]
    gives_up = award > 4_495.40 - 2_512.08
    assert (award > 0).sum() > gives_up.sum() > 0
    np.testing.assert_allclose(benefit, ~gives_up * 4_495.40, atol=0.01)


def test_the_benefit_or_the_element_whichever_brings_the_childcare():
    # The apprentice on £8,000 earns enough alone. Their partner needs the
    # element for the family to have childcare, so the couple elect them.
    apprentice = {
        **EITHER,
        "employment_income_before_lsr": 8_000,
        "hours_worked": 900,
        "qualifies_for_apprentice_minimum_wage": True,
    }
    people = family(apprentice, {}, 3)
    # Targeted hours in the first term, universal hours in the next two.
    extra = 15 * 38 * (8.90 + 2 * 6.61) / 3
    for result in in_every_order(people, [ENTITLED, HOLDER, HOURS], family=SAME_PERSON):
        assert not any(result[ENTITLED].values())
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(extra, abs=0.02)


@pytest.mark.parametrize("entered", [False, True])
def test_allowance_outside_a_single_claim(entered):
    partner = {"uc_is_ineligible_partner": True}
    worker = {"employment_income_before_lsr": 5_000}
    if entered:
        partner["carers_allowance"] = 86.45 * 52
        worker["carers_allowance"] = 0
    people = family(worker, partner, would_claim_carers_allowance=not entered)
    variables = ["carers_allowance", HOLDER, "uc_carer_element", "universal_credit"]
    # The couple elect the claimant, who can have the element too, unless the
    # allowance is entered for the partner outside the claim.
    name, element = ("second", 0) if entered else ("first", 209.34 * 12)
    for result in in_every_order(people, variables, family=SAME_PERSON):
        assert result["carers_allowance"][name] == pytest.approx(86.45 * 52)
        assert holders(result) == ([] if entered else ["first"])
        assert result["uc_carer_element"] == pytest.approx(element, abs=0.01)
        assert result["universal_credit"] == pytest.approx(
            14_074.48 + element, abs=0.02
        )


@pytest.mark.parametrize("hours", [0, 10])
def test_esa_history_preserves_both_elements(hours):
    people = family(
        {},
        {
            "esa_income_reported": 2_000,
            "esa_includes_support_component": False,
            "hours_worked": hours,
        },
        would_claim_carers_allowance=True,
        is_disabled_for_benefits=True,
    )
    limited = "uc_limited_capability_for_WRA"
    variables = [
        "carers_allowance",
        limited,
        HOLDER,
        "uc_LCWRA_element",
        "uc_carer_element",
        "universal_credit",
    ]
    for result in in_every_order(people, variables, family=SAME_PERSON):
        assert result[limited]["first"] and not result[limited]["second"]
        assert result["carers_allowance"]["second"] == pytest.approx(86.45 * 52)
        assert holders(result) == ["second"]
        assert result["uc_LCWRA_element"] == pytest.approx(429.80 * 12)
        assert result["uc_carer_element"] == pytest.approx(209.34 * 12)
        assert result["universal_credit"] == pytest.approx(24_649, abs=0.02)


@pytest.mark.parametrize(
    "age, region, income, expected",
    [
        (
            70,
            "NORTH_WEST",
            {"state_pension": 9_000, "private_pension_income": 20_000},
            30_581.40,
        ),
        (70, "NORTH_WEST", {"state_pension": 9_000}, 13_615.40),
        (70, "SCOTLAND", {"state_pension": 9_000}, 14_234.95),
        (58, "NORTH_WEST", {"esa_contrib": 7_000}, 11_415.40),
        (58, "NORTH_WEST", {"private_pension_income": 30_000}, 31_181.40),
    ],
)
def test_younger_family_head_keeps_carer_benefit(age, region, income, expected):
    # Review's main benchmarks include £86.45 x 52 before any overlap.
    carer = {"care_hours": 35, "would_claim_carers_allowance": True}
    people = {
        "head": {**carer, "age": 60 if age == 70 else 50, "is_benunit_head": True},
        "elder": {**carer, "age": age, "is_benunit_head": False, **income},
    }
    for result in in_every_order(people, ["household_net_income"], region=region):
        assert round(result["household_net_income"], 2) == expected


def test_apprentice_family_head_earns_enough_without_allowance():
    people = family(
        {
            "employment_income_before_lsr": 8_000,
            "hours_worked": 900,
            "qualifies_for_apprentice_minimum_wage": True,
            "is_benunit_head": True,
        },
        {"is_benunit_head": False},
        child_age=3,
        would_claim_carers_allowance=True,
    )
    variables = ["carers_allowance", HOLDER, HOURS, "universal_credit"]
    for result in in_every_order(people, variables, family=SAME_PERSON):
        assert result["carers_allowance"]["second"] == pytest.approx(86.45 * 52)
        assert holders(result) == ["second"]
        # Targeted hours in the first term, universal hours in the next two.
        extra = 15 * 38 * (8.90 + 2 * 6.61) / 3
        assert result[HOURS] == pytest.approx(extra, abs=0.02)
        assert result["universal_credit"] == pytest.approx(19_491.40, abs=0.02)


@pytest.mark.parametrize("head", ["first", "second"])
def test_household_head_breaks_an_otherwise_exact_tie(head):
    people = family({}, {})
    for name, member in people.items():
        member["is_household_head"] = name == head
    for result in in_every_order(people, [HOLDER], family=SAME_PERSON):
        assert holders(result) == [head]


PENSIONS = {"state_pension": 9_000, "private_pension_income": 20_000}
DISABLED = {"is_disabled_for_benefits": True}


@pytest.mark.parametrize(
    "year, region, head, partner, expected",
    [
        (2026, "NORTH_WEST", DISABLED, PENSIONS, 30_581.40),
        (2024, "NORTHERN_IRELAND", DISABLED, PENSIONS, 30_055.30),
        (2016, "NORTH_WEST", DISABLED, PENSIONS, 28_902.20),
        (
            2026,
            "NORTH_WEST",
            {"age": 50, **DISABLED},
            {"age": 58, "private_pension_income": 30_000},
            31_181.40,
        ),
        (
            2026,
            "NORTH_WEST",
            {"employment_income_before_lsr": 10_590},
            PENSIONS,
            40_416.32,
        ),
        (
            2026,
            "NORTH_WEST",
            {
                "age": 20,
                "employment_income_before_lsr": 9_000,
                "qualifies_for_apprentice_minimum_wage": True,
            },
            {"age": 22, "esa_contrib": 7_000},
            20_415.40,
        ),
    ],
)
def test_childless_head_keeps_allowance(year, region, head, partner, expected):
    # Review benchmarks include 52 weeks at £62.10, £81.90 or £86.45.
    carer = {"care_hours": 35, "would_claim_carers_allowance": True}
    people = {
        "head": {**carer, "age": 60, "is_benunit_head": True, **head},
        "partner": {**carer, "age": 70, "is_benunit_head": False, **partner},
    }
    for result in in_every_order(people, ["household_net_income"], year, region):
        assert round(result["household_net_income"], 2) == expected


def test_overlap_before_pay():
    carer = {"age": 60, "care_hours": 35, "would_claim_carers_allowance": True}
    people = {
        "worker": {**carer, "employment_income_before_lsr": 5_000},
        "partner": {**carer, "esa_contrib": 7_000},
    }
    for result in in_every_order(people, ["household_net_income", "carers_allowance"]):
        # Gross income plus the £100 Household Energy Payment, less
        # the £180 colour TV licence in 2026-27.
        gross = 5_000 + 7_000 + 86.45 * 52
        assert round(result["household_net_income"], 2) == gross + 100 - 180
        assert round(result["household_net_income"], 2) == 16_415.40
        assert result["carers_allowance"]["worker"] == pytest.approx(86.45 * 52)


def couple(first, second, **both):
    """Two partners who both care and would claim the benefit."""
    carer = {"care_hours": 35, "would_claim_carers_allowance": True, **both}
    return {"first": {**carer, **first}, "second": {**carer, **second}}


HEAD = {"age": 60, "is_benunit_head": True, **DISABLED}
PENSIONER = {"age": 70, "is_benunit_head": False, "state_pension": 11_500}
ESA = {"esa_contrib": 7_000}
ON_ESA = {"age": 58, "is_benunit_head": False, **ESA}
NET = "household_net_income"


COUNCIL_TENANT = {"region": "LONDON", "rent": 6_000, "tenure_type": "RENT_FROM_COUNCIL"}


@pytest.mark.parametrize(
    "year, home, rows",
    [
        (
            2026,
            {"region": "NORTH_WEST"},
            [
                # State Pension cancels the partner's allowance, so electing
                # the partner to free the carer element for a small award of
                # Universal Credit would cost the head's £86.45 a week.
                (HEAD, PENSIONER, 0, 16_115.40),
                (HEAD, PENSIONER, 1_000, 17_115.40),
                (HEAD, PENSIONER, 2_000, 18_115.40),
                (HEAD, PENSIONER, 3_000, 18_981.40),
                (HEAD, PENSIONER, 4_000, 19_781.40),
                (HEAD, PENSIONER, 5_000, 20_581.40),
                # So does contributory ESA. The two elections are worth the
                # same at a pension of £4,177.92. Below it the couple take
                # Universal Credit.
                (HEAD, ON_ESA, 3_000, 15_593.32),
                (HEAD, ON_ESA, 4_177, 15_593.32),
                (HEAD, ON_ESA, 4_179, 15_594.40),
                (HEAD, ON_ESA, 4_500, 15_915.40),
                (HEAD, ON_ESA, 7_500, 18_915.40),
                # The same with nobody stated as the head.
                ({"age": 62, **DISABLED}, {"age": 60, **ESA}, 3_000, 15_593.32),
                ({"age": 62, **DISABLED}, {"age": 60, **ESA}, 7_500, 18_915.40),
            ],
        ),
        (
            2026,
            COUNCIL_TENANT,
            [(HEAD, PENSIONER, 6_000, 21_381.40), (HEAD, PENSIONER, 9_000, 23_781.40)],
        ),
        (
            2024,
            {"region": "NORTHERN_IRELAND"},
            [
                (HEAD, {**ON_ESA, "esa_contrib": 6_500}, 3_000, 14_615.70),
                (HEAD, {**ON_ESA, "esa_contrib": 6_500}, 7_500, 18_089.30),
            ],
        ),
        (
            2019,
            {"region": "WALES"},
            [
                (
                    {**HEAD, "age": 55},
                    {**ON_ESA, "age": 64, "esa_contrib": 5_000},
                    pension,
                    expected,
                )
                for pension, expected in ((3_000, 11_788.98), (6_000, 14_285.30))
            ],
        ),
    ],
)
def test_a_small_award_does_not_take_the_benefit_away(year, home, rows):
    homes = []
    for head, partner, pension, _ in rows:
        people = couple(head, {**partner, "private_pension_income": pension})
        pair = list(people.values())
        homes += [(pair, home), (pair[::-1], home)]
    expected = np.repeat([row[-1] for row in rows], 2)
    net = simulated(homes, year).calculate(NET, year)
    np.testing.assert_allclose(net, expected, atol=0.02)


def test_the_scottish_supplement_counts_in_the_total():
    # Electing the head pays £4,495.40 and a supplement of £608.40, but the
    # head's own element for limited capability then takes the carer element
    # away. The partner's State Pension cancels both payments, and the couple
    # still have more: £15,866.47, all from Universal Credit and the pension.
    people = couple(HEAD, {**PENSIONER, "state_pension": 9_000})
    variables = [NET, "carer_support_payment", "scottish_carer_supplement"]
    stated = in_every_order(people, variables, region="SCOTLAND", family=SAME_PERSON)
    for result in stated:
        assert result[NET] == pytest.approx(15_866.47, abs=0.02)
        assert not any(result["carer_support_payment"].values())
    # They may care for two people if nothing says that it is one. Then the head
    # can have the payment and the partner the element: £608.40 more.
    for result in in_every_order(people, variables, region="SCOTLAND"):
        assert result[NET] == pytest.approx(16_474.87, abs=0.02)
        assert result["carer_support_payment"]["first"] == pytest.approx(4_495.40)


def test_a_marginal_rise_does_not_end_the_benefit():
    # The couple choose again on the higher pay, and only lose the basic rate.
    people = couple(
        {**HEAD, "employment_income_before_lsr": 8_000, "hours_worked": 600},
        {**PENSIONER, "private_pension_income": 4_000},
    )
    for result in in_every_order(people, [NET, "marginal_tax_rate"]):
        assert result[NET] == pytest.approx(27_544.32, abs=0.02)
        assert result["marginal_tax_rate"]["first"] == pytest.approx(0.2, abs=0.001)


@pytest.mark.parametrize("esa", [4_500, 6_000])
def test_part_of_the_benefit_left_after_an_overlap_is_not_all_of_it(esa):
    # The partner's ESA would leave a few pounds of the allowance, or none. The
    # worker keeps the whole of it.
    people = couple(
        {"employment_income_before_lsr": 9_000}, {"esa_contrib": esa}, age=35
    )
    variables = ["carers_allowance", "carers_allowance_pre_overlap"]
    for result in in_every_order(people, variables, 2030, "NORTHERN_IRELAND"):
        assert result["carers_allowance"]["first"] > 4_495.40
        assert result["carers_allowance"] == result["carers_allowance_pre_overlap"]


@pytest.mark.parametrize(
    "report",
    [{"carers_allowance_reported": 2_000}, {"receives_carers_allowance": True}],
)
def test_a_reported_benefit_stays_with_that_partner(report):
    # The partner's State Pension cancels it, which costs the couple £4,322.08.
    people = couple(HEAD, {**PENSIONER, "private_pension_income": 4_000, **report})
    entitled = "is_entitled_to_carer_benefit"
    for result in in_every_order(people, [NET, entitled], family=SAME_PERSON):
        assert result[entitled] == {"first": False, "second": True}
        assert result[NET] == pytest.approx(15_459.32, abs=0.02)


@pytest.mark.parametrize("claims", [True, False])
@pytest.mark.parametrize("fact", ["savings_interest_income", "is_blind"])
def test_equal_totals_never_turn_on_listing_order(claims, fact):
    # The two differ only in a fact that no rule here ranks.
    people = family({fact: 1}, {}, 6, would_claim_carers_allowance=claims)
    elected = couple_carer_award.ELECTION
    for result in in_every_order(people, [HOLDER, elected], family=SAME_PERSON):
        assert holders(result) == ["second"]
        assert result[elected]["second"] and not result[elected]["first"]


def test_two_couples_in_a_home_choose_for_themselves():
    small = couple(HEAD, {**PENSIONER, "private_pension_income": 4_000})
    larger = couple({**HEAD, "age": 50}, {**ON_ESA, "age": 48})
    people = {
        **small,
        **{f"other {name}": facts for name, facts in larger.items()},
    }
    families = {"family": list(small), "others": list(people)[2:]}
    entitled = "is_entitled_to_carer_benefit"
    for same, head_has_it in ((SAME_PERSON, False), ({}, True)):
        # Unless an input says they care for one person, the other head can
        # have the benefit and their partner the element, for as much.
        for result in in_every_order(
            people, [entitled], families=families, family=same
        ):
            assert result[entitled] == {
                "first": True,
                "second": False,
                "other first": head_has_it,
                "other second": not head_has_it,
            }


# Letting income on which the landlord chooses how to be taxed.
LET = {
    "property_rental_income": 2_000,
    "property_income": 1_900,
    "property_finance_costs": 950,
}


def drawn_couples(seed, number):
    """Couples whose choice can move benefits and tax, one family to a home."""
    r = Random(seed)
    homes = []
    for _ in range(number):
        young = r.choice([24, 35, 60])
        ages = r.choice([(young, young), (young + 3, young), (70, 55), (70, 70)])
        pair = []
        for age in ages:
            worker = age < 66
            pair.append(
                {
                    "age": age,
                    "is_claimant_or_partner": True,
                    "care_hours": 35,
                    "would_claim_carers_allowance": r.random() < 0.8,
                    "is_disabled_for_benefits": r.random() < 0.4,
                    "employment_income_before_lsr": worker
                    * r.choice([0, 0, 5_400, 10_590]),
                    "esa_contrib": worker * r.choice([0, 0, 4_300, 7_000]),
                    "state_pension": (not worker) * r.choice([2_000, 9_000, 11_500]),
                    "private_pension_income": (age > 55) * r.choice([0, 4_000, 18_000]),
                    "capital_gains_before_response": r.choice([0, 0, 0, 40_000]),
                    **r.choice([{}, {}, {}, LET]),
                }
            )
        child = {"age": r.choice([1, 3, 9]), "is_claimant_or_partner": False}
        home = {
            "region": r.choice(["NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]),
            "rent": r.choice([0, 6_000]),
            "tenure_type": "RENT_FROM_COUNCIL",
            "council_tax": 1_500,
        }
        homes.append((pair + [child] * (max(ages) < 50), home))
    return homes


SAME = "partners_care_for_same_severely_disabled_person"


def simulated(homes, year, family={SAME: True}):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, home) in enumerate(homes):
        names = [f"{i} {j}" for j in range(len(people))]
        for name, facts in zip(names, people):
            situation["people"][name] = {k: {year: v} for k, v in facts.items()}
        situation["benunits"][f"family {i}"] = {
            "members": names,
            **{key: {year: value} for key, value in family.items()},
        }
        situation["households"][f"home {i}"] = {
            "members": names,
            **{k: {year: v} for k, v in home.items()},
        }
    return Simulation(situation=situation)


@pytest.mark.parametrize("year", [2016, 2019, 2022, 2026, 2030])
def test_every_couple_has_the_better_of_the_two_elections(year):
    homes = drawn_couples(3382 + year, 40)
    # Each home with its first carer elected, and then with its second.
    both = simulated(homes * 2, year)
    elected = [np.arange(len(p)) == n for n in (0, 1) for p, _ in homes]
    both.set_input(couple_carer_award.ELECTION, year, np.concatenate(elected))
    elections = both.calculate(NET, year)
    # A partner without the benefit can be elected only for a carer element
    # that Universal Credit pays.
    paid = both.calculate("universal_credit", year, map_to="person") > 0
    has = [both.calculate(name, year).astype(bool) for name in (ENTITLED, HOLDER)]
    lawful = has[0] | (has[1] & paid) | ~np.concatenate(elected)
    starts = np.cumsum([0] + [len(p) for p, _ in homes * 2])[:-1]
    lawful = np.logical_and.reduceat(lawful, starts).reshape(2, -1)
    # Where neither could have it, any choice will do.
    lawful |= ~lawful.any(axis=0)
    elections = np.where(lawful, elections.reshape(2, -1), -np.inf)
    best = elections.max(axis=0)
    assert (np.abs(elections[0] - elections[1]) > 100).sum() > 5
    # Reversing each couple moves neither the total nor the choice.
    turned = [([p[1], p[0], *p[2:]], home) for p, home in homes]
    simulation = simulated(homes + turned, year)
    np.testing.assert_allclose(
        simulation.calculate(NET, year).reshape(2, -1), [best, best], atol=0.02
    )
    starts = np.cumsum([0] + [len(people) for people, _ in homes])
    for name in ("is_entitled_to_carer_benefit", HOLDER):
        listed, relisted = simulation.calculate(name, year).reshape(2, -1)
        for start, (people, _) in zip(starts, homes):
            here, there = (v[start : start + 2].tolist() for v in (listed, relisted))
            assert people[0] == people[1] or here == there[::-1], people


@pytest.mark.parametrize("year", [2016, 2022, 2026, 2030])
def test_a_couple_who_may_care_for_two_people_never_have_less(year):
    # Each home with its first carer elected, then its second, then with a
    # benefit for one partner and the element for the other, as before.
    homes = drawn_couples(9_000 + year, 40)
    each = simulated(homes * 3, year, {})
    marks = [(1, 0), (0, 1), (1, 1)]
    elected = [
        np.array([*mark, *[0] * (len(p) - 2)]) for mark in marks for p, _ in homes
    ]
    elected = np.concatenate(elected).astype(bool)
    each.set_input(couple_carer_award.ELECTION, year, elected)
    nets = each.calculate(NET, year).reshape(3, -1)
    turned = [([p[1], p[0], *p[2:]], home) for p, home in homes]
    chosen = simulated(homes + turned, year, {})
    net = chosen.calculate(NET, year).reshape(2, -1)
    np.testing.assert_allclose(net[0], net[1], atol=0.02)
    assert (net >= nets[2] - 0.02).all()
    assert (net <= nets.max(axis=0) + 0.02).all()


@pytest.mark.parametrize("year", [2018, 2026])
def test_the_choice_does_not_turn_on_what_is_asked_first(year):
    # Several rules work out a benefit on a branch with one of its own results
    # changed. The couples' choice there is the one they make anyway.
    homes = drawn_couples(year, 30)
    names = (couple_carer_award.ELECTION, NET)
    simulation = simulated(homes, year)
    expected = [simulation.calculate(name, year) for name in names]
    for first in (
        NET,
        "tax_credits_applicable_income",
        "pension_credit",
        "council_tax_benefit",
        "income_tax",
        "universal_credit",
        "extended_childcare_entitlement",
        "is_cared_for_by_carer_benefit_recipient",
    ):
        simulation = simulated(homes, year)
        simulation.calculate(first, year)
        for name, values in zip(names, expected):
            np.testing.assert_array_equal(
                simulation.calculate(name, year), values, first
            )


def test_capital_gains_tax_counts_in_the_total():
    # Either partner's allowance would bear 20% income tax. The head's would
    # also push £4,495.40 of gains from the 18% rate to 24%, so the couple
    # elect the other. Of the £57,000 above the exempt amount, £37,700 less
    # £7,430 of taxable income is taxed at 18%.
    pension = {"private_pension_income": 20_000}
    people = couple(
        {"is_benunit_head": True, "capital_gains_before_response": 60_000, **pension},
        {"is_benunit_head": False, **pension},
        age=60,
    )
    tax = "capital_gains_tax"
    for result in in_every_order(people, ["carers_allowance", tax]):
        assert result["carers_allowance"]["second"] == pytest.approx(86.45 * 52)
        assert result[tax]["first"] == pytest.approx(
            30_270 * 0.18 + 26_730 * 0.24, abs=0.02
        )


def test_the_trial_leaves_no_trace():
    homes = drawn_couples(1, 12)
    simulation = simulated(homes, 2026)
    inputs = set(simulation._user_input_keys)
    simulation.calculate(couple_carer_award.ELECTION, 2026)
    assert not simulation.branches
    assert set(simulation._user_input_keys) == inputs
    held = {
        (name, branch)
        for population in simulation.populations.values()
        for name, holder in population._holders.items()
        for branch, _ in holder.get_known_branch_periods()
    }
    assert {branch for _, branch in held} == {"default"}
    # Nothing that follows from the choice is held yet.
    assert not {name for name, _ in held} & {"universal_credit", "income_tax", NET}


def test_building_a_simulation_tries_no_election(monkeypatch):
    # The Universal Credit rebalancing stores the health element for 2026 to
    # 2032 as each simulation is built. Seven trials there took half a minute.
    tried = []
    total_with = couple_carer_award._total_with

    def recording(simulation, period, *elections):
        tried.append(period.start.year)
        return total_with(simulation, period, *elections)

    monkeypatch.setattr(couple_carer_award, "_total_with", recording)
    simulation = simulated(drawn_couples(2, 12), 2026)
    assert not tried
    simulation.calculate(NET, 2026)
    assert tried == [2026]
    # Nor does a rule that asks about the same couples on a branch, such as the
    # Marriage Allowance, try their elections again.
    simulated(drawn_couples(4, 40), 2018).calculate(NET, 2018)
    assert tried == [2026, 2018]


def test_nothing_after_the_election_is_worked_out_twice(monkeypatch):
    # Core drops what may depend on an input that a rule sets in a branch. If
    # the trials counted there, the rest would take three times the work, and
    # nest close to Python's limit of 1,000 frames.
    homes = drawn_couples(4, 40)
    run = Simulation._run_formula
    runs = []

    def counting(simulation, *args):
        runs[-1] += 1
        return run(simulation, *args)

    for tries in (True, False):
        if not tries:
            monkeypatch.setattr(
                couple_carer_award, "_best_position", lambda p, w, first, *_: first
            )
        simulation = simulated(homes, 2018)
        simulation.calculate(couple_carer_award.ELECTION, 2018)
        with monkeypatch.context() as patch:
            patch.setattr(Simulation, "_run_formula", counting)
            runs.append(0)
            simulation.calculate(NET, 2018)
    assert 0 < runs[0] < 1.2 * runs[1]


def test_only_couples_with_a_choice_are_tried(monkeypatch):
    def refuse(*_):
        raise AssertionError("no couple here has a choice")

    monkeypatch.setattr(couple_carer_award, "_total_with", refuse)
    first, second = {"age": 40, **DISABLED}, {"age": 38, "esa_contrib": 7_000}
    declines = {"would_claim_carers_allowance": False}
    for people, same, year in (
        (couple(first, second), False, 2026),
        (couple(first, {**second, "care_hours": 34}), True, 2026),
        (couple(first, {**second, "carers_allowance_reported": 2_000}), True, 2026),
        (couple(first, second, **declines), True, 2026),
        # Before 2016-17 one could have the allowance and the other the element.
        (couple(first, {**second, **declines}), True, 2015),
    ):
        in_every_order(people, [NET], year, family={SAME: same})
    # An older child does not bring the free childcare.
    in_every_order(family(WORKER, {}, 5), [NET], family=SAME_PERSON)
    with pytest.raises(AssertionError):
        in_every_order(couple(first, second), [NET], family={SAME: True})
