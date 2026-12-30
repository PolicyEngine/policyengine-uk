"""Which partner holds the carer element: by the facts, then listing order.

Partners who care for the same person get one Universal Credit carer element
between them. Only a partner entitled to the carer benefit can have it. Between
two who can, the model gives it to the elder; for partners of the same age the
order they were entered used to decide, and with it extended childcare (#3339).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLE = {"is_claimant_or_partner": True, "is_parent": True}
CHILD = {"is_claimant_or_partner": False}


def in_every_order(people, variables, year=2026, region="NORTH_WEST", **options):
    """Each variable's results with ``people`` as entered, reversed, and with
    the children first: one household each, in one simulation. A person's
    variable gives a dictionary by name, and a family's the first family's
    number."""
    families = options.pop("families", {"family": list(people)})
    family = options.pop("family", {})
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


def test_the_elder_still_comes_first():
    people = family({**WORKER, "age": 36}, {})
    for result in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(result) == ["first"]
        assert result[HOURS] == 0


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
    # claims the benefit, so their partner can't hold the element, though that
    # would bring the childcare.
    people = family(
        {
            "employment_income_before_lsr": 8_000,
            "hours_worked": 900,
            "qualifies_for_apprentice_minimum_wage": True,
            "would_claim_carers_allowance": True,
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


@pytest.mark.parametrize("entered", [False, True])
def test_allowance_outside_single_claim_blocks_element(entered):
    partner = {"uc_is_ineligible_partner": True}
    worker = {"employment_income_before_lsr": 5_000}
    if entered:
        partner["carers_allowance"] = 86.45 * 52
        worker["carers_allowance"] = 0
    people = family(worker, partner, would_claim_carers_allowance=not entered)
    variables = ["carers_allowance", HOLDER, "uc_carer_element", "universal_credit"]
    for result in in_every_order(people, variables, family=SAME_PERSON):
        # Reg 3(3) and reg 29. Only the worker can add £209.34 a month.
        # An entered payment to the other partner prevents that election.
        recipient = "second" if entered else "first"
        element = 0 if entered else 12 * 209.34
        assert result["carers_allowance"][recipient] == pytest.approx(86.45 * 52)
        assert holders(result) == ([] if entered else ["first"])
        assert result["uc_carer_element"] == pytest.approx(element, abs=0.01)
        assert result["universal_credit"] == pytest.approx(
            14_074.48 + element, abs=0.01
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


def mixed_age_carers(state_pension, private_pension):
    """A disabled head of 60 and a partner of 70 who care for one person."""
    carer = {"care_hours": 35, "would_claim_carers_allowance": True}
    pensions = {
        "state_pension": state_pension,
        "private_pension_income": private_pension,
    }
    return {
        "head": {**carer, "age": 60, "is_benunit_head": True, **DISABLED},
        "partner": {**carer, "age": 70, "is_benunit_head": False, **pensions},
    }


# £200 of winter fuel less the £180 television licence. The £100 Household
# Energy Payment doesn't reach Northern Ireland.
OTHER = {"NORTH_WEST": 120, "NORTHERN_IRELAND": 20}
# Universal Credit with limited capability for work brings £25 for each cold
# week of an average winter: 0.52 weeks and 0.19 weeks.
COLD_WEATHER = {"NORTH_WEST": 13, "NORTHERN_IRELAND": 4.75}


@pytest.mark.parametrize("region", list(OTHER))
@pytest.mark.parametrize(
    "private_pension, tax",
    [
        # 20% above £12,570 of pensions, less the £252 Marriage Allowance.
        (1_000, 0),
        (3_000, 386 - 252),
        (4_000, 586 - 252),
        (5_000, 786 - 252),
    ],
)
def test_small_uc_award_does_not_take_the_allowance(region, private_pension, tax):
    # The partner's State Pension would cancel the allowance. Moving it there
    # gives Universal Credit of £4,173.32 less the private pension.
    people = mixed_age_carers(11_500, private_pension)
    variables = ["carers_allowance", "universal_credit", "household_net_income"]
    allowance = 86.45 * 52
    for result in in_every_order(people, variables, region=region):
        assert result["carers_allowance"]["head"] == pytest.approx(allowance)
        assert result["universal_credit"] == 0
        assert result["household_net_income"] == pytest.approx(
            11_500 + private_pension - tax + allowance + OTHER[region], abs=0.01
        )


@pytest.mark.parametrize("region", list(OTHER))
@pytest.mark.parametrize(
    "private_pension, credit",
    [(177.91, 4_495.41), (177.92, 0), (177.93, 0)],
)
def test_the_larger_of_uc_and_the_allowance_decides(region, private_pension, credit):
    # £666.97, £429.80 and £209.34 a month for the couple, limited capability
    # and caring, less £11,000 and the private pension: £4,495.40 of Universal
    # Credit at £177.92, as much as the allowance. A tie leaves it to the head.
    people = mixed_age_carers(11_000, private_pension)
    variables = ["carers_allowance", "universal_credit", "household_net_income"]
    for result in in_every_order(people, variables, region=region):
        assert result["universal_credit"] == pytest.approx(credit, abs=0.005)
        allowance = 0 if credit else 86.45 * 52
        cold_weather = COLD_WEATHER[region] if credit else 0
        assert result["carers_allowance"]["head"] == pytest.approx(allowance)
        assert result["carers_allowance"]["partner"] == 0
        assert result["household_net_income"] == pytest.approx(
            11_000
            + private_pension
            + allowance
            + credit
            + OTHER[region]
            + cold_weather,
            abs=0.005,
        )


def test_an_entered_uc_award_does_not_take_the_allowance():
    # The election can't raise an award that is entered.
    people = mixed_age_carers(11_500, 3_000)
    for result in in_every_order(
        people, ["carers_allowance"], family={"universal_credit": 1_000}
    ):
        assert result["carers_allowance"]["head"] == pytest.approx(86.45 * 52)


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


@pytest.mark.parametrize("reported", [None, "first", "second"])
@pytest.mark.parametrize("pay", [0, 5_000])
def test_single_claim_election(reported, pay):
    people = family(
        {"uc_is_ineligible_partner": True},
        {"employment_income_before_lsr": pay, "uc_is_ineligible_partner": False},
        would_claim_carers_allowance=True,
    )
    for name in ("first", "second"):
        people[name]["carers_allowance_reported"] = int(reported == name)
    # Reg 3(3) and reg 29. Only the second partner is a claimant.
    variables = ["carers_allowance", HOLDER, "uc_carer_element"]
    for row in in_every_order(people, variables, family=SAME_PERSON):
        assert row["carers_allowance"][reported or "second"] == pytest.approx(
            52 * 86.45, abs=0.01
        )
        outside = reported == "first"
        assert holders(row) == ([] if outside else ["second"])
        assert row["uc_carer_element"] == pytest.approx(
            0 if outside else 12 * 209.34, abs=0.01
        )


@pytest.mark.parametrize(
    "route",
    [
        "tax_free_childcare_self_employment_start_up_period",
        "extended_childcare_entitlement_on_specified_leave",
    ],
)
def test_parent_qualifying_without_a_caring_benefit(route):
    people = family({route: True}, {}, would_claim_carers_allowance=True)
    for row in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(row) == ["second"]
        # Targeted hours cover 15 hours from September.
        extra = 38 * (30 * 12.04 + 2 * 15 * 8.90) / 3
        assert row[HOURS] == pytest.approx(extra, abs=0.01)


def test_worker_elected_for_element_without_allowance():
    people = family({**WORKER, HOLDER: True}, {HOLDER: False})
    for row in in_every_order(
        people, [HOLDER, HOURS, "uc_carer_element"], family=SAME_PERSON
    ):
        assert holders(row) == ["first"]
        assert row[HOURS] == 0
        assert row["uc_carer_element"] == pytest.approx(12 * 209.34, abs=0.01)


@pytest.mark.parametrize("elder", [True, False])
def test_reported_pensioner_keeps_entitlement_even_if_unpaid(elder):
    carer = {"care_hours": 35, "would_claim_carers_allowance": True}
    people = {
        "elder": {
            **carer,
            "age": 71,
            "state_pension": 5_200,
            "carers_allowance_reported": int(elder),
        },
        "younger": {**carer, "age": 70, "carers_allowance_reported": int(not elder)},
    }
    variables = ["carers_allowance", "is_entitled_to_carer_benefit"]
    for row in in_every_order(people, variables, 2030, family=SAME_PERSON):
        assert row["is_entitled_to_carer_benefit"] == {
            "elder": elder,
            "younger": not elder,
        }
        assert row["carers_allowance"]["elder"] == 0
        # Projected full rate, below the elder's State Pension.
        assert row["carers_allowance"]["younger"] == pytest.approx(
            0 if elder else 5_015.13, abs=0.01
        )
