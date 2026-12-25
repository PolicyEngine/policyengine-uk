"""Which partner holds the carer element.

It does not depend on the order they are entered, unless they are alike in every
fact that the model ranks them by. Partners who care for the same person get one Universal Credit carer element
between them. Whoever has Carer's Allowance or Carer Support Payment for that
person holds it (SSCBA 1992 s. 70(7) and (7A)). Otherwise the model gives it to
the elder; for partners of the same age the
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


def test_a_household_head_counts_where_no_family_head_is_named():
    # Two on £9,000, where only the apprentice earns enough on their own. The
    # other heads the household, so holds the element, and childcare follows.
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


APPRENTICE = {"qualifies_for_apprentice_minimum_wage": True}


def test_the_partner_with_carers_allowance_holds_it():
    """One person only can have both for the same child. The apprentice earns
    £8,000, enough for the childcare at their own minimum wage, and has the
    allowance, £86.45 x 52. The other has no pay and nothing that excuses it, so
    there are no extended hours. On main they were £4,202.80 in one order."""
    people = family(
        {
            "employment_income_before_lsr": 8_000,
            "hours_worked": 900,
            "would_claim_carers_allowance": True,
            **APPRENTICE,
        },
        {},
        3,
    )
    variables = [HOLDER, HOURS, "carers_allowance", "uc_carer_element"]
    for result in in_every_order(people, variables, family=SAME_PERSON):
        assert holders(result) == ["first"]
        assert result["carers_allowance"]["first"] == pytest.approx(4_495.40, abs=0.01)
        assert result["carers_allowance"]["second"] == 0
        assert result["uc_carer_element"] == pytest.approx(2_512.08, abs=0.01)
        assert result[HOURS] == 0


@pytest.mark.parametrize(
    "region, year, benefit",
    [
        ("NORTHERN_IRELAND", 2023, "carers_allowance"),
        ("SCOTLAND", 2026, "carer_support_payment"),
    ],
)
def test_a_carer_benefit_comes_before_age_and_earnings(region, year, benefit):
    # The younger partner earns £5,000 and has the benefit. The elder has no pay.
    people = family(
        {
            "age": 30,
            "employment_income_before_lsr": 5_000,
            "would_claim_carers_allowance": True,
        },
        {},
    )
    for result in in_every_order(
        people, [HOLDER, benefit], year, region, family=SAME_PERSON
    ):
        assert result[benefit]["first"] > 0
        assert result[benefit]["second"] == 0
        assert holders(result) == ["first"]


def test_a_reported_allowance_leaves_the_partner_no_element():
    """The one who reports the allowance has the LCWRA element, so can't hold
    this one too (reg. 29(4)), and the allowance keeps it from the other."""
    people = family(
        {
            "carers_allowance_reported": 4_495.40,
            "would_claim_carers_allowance": True,
            "uc_limited_capability_for_WRA": True,
        },
        {},
    )
    for result in in_every_order(
        people, [HOLDER, "uc_carer_element"], family=SAME_PERSON
    ):
        assert holders(result) == []
        assert result["uc_carer_element"] == 0
    apart = {"partners_care_for_same_severely_disabled_person": False}
    for result in in_every_order(people, [HOLDER], family=apart):
        assert holders(result) == ["second"]


@pytest.mark.parametrize("apprentice_pay", [8_000, 9_000])
@pytest.mark.parametrize(
    "region, child_age, childcare, amount",
    [
        ("NORTH_WEST", 2, HOURS, AGED_2),
        ("WALES", 3, "wales_childcare_offer", 7_003.50),
    ],
)
def test_the_one_who_cannot_earn_enough_alone_holds_it(
    apprentice_pay, region, child_age, childcare, amount
):
    # 16 x 52 x £8.00 = £6,656 is enough for the apprentice, and 16 x 52 x
    # £12.71 = £10,574.72 for the other, who is on £9,000.
    people = family(
        {"employment_income_before_lsr": apprentice_pay, **APPRENTICE},
        {"employment_income_before_lsr": 9_000},
        child_age,
    )
    results = in_every_order(
        people, [HOLDER, childcare], region=region, family=SAME_PERSON
    )
    for result in results:
        assert holders(result) == ["second"]
        assert result[childcare] == pytest.approx(amount, abs=0.5)


def test_pay_entered_as_employment_income_counts():
    """Through the situation, and through set_input after the simulation is
    built. A marginal rise in it still moves nothing."""
    pay = {"employment_income": 30_000, "hours_worked": 0}
    for result in in_every_order(
        family(pay, {}), [HOLDER, HOURS, "marginal_tax_rate"], family=SAME_PERSON
    ):
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_2, abs=0.5)
        assert 0 < result["marginal_tax_rate"]["first"] < 1
    for worker in (0, 1):
        names = ["one", "two"]
        members = dict(zip(names, list(family({}, {}).values())[:2]))
        members["disabled"] = {"age": 8, **CHILD, "dla_sc_category": "HIGHER"}
        simulation = Simulation(
            situation={
                "people": {
                    name: {key: {2026: value} for key, value in inputs.items()}
                    for name, inputs in members.items()
                },
                "benunits": {
                    "family": {
                        "members": list(members),
                        "partners_care_for_same_severely_disabled_person": {2026: True},
                    }
                },
                "households": {"home": {"members": list(members)}},
            }
        )
        earnings = np.zeros(3)
        earnings[worker] = 30_000
        simulation.set_input("employment_income", 2026, earnings)
        assert simulation.calculate(HOLDER, 2026).tolist() == [
            worker == 1,
            worker == 0,
            False,
        ]


REPORTS = {"carers_allowance_reported": 4_495.40, "would_claim_carers_allowance": True}
LIMITED = {"uc_limited_capability_for_WRA": True}


@pytest.mark.parametrize("ages", [(40, 35), (30, 35), (35, 35)])
def test_with_two_limited_carers_the_one_with_the_allowance_holds_it(ages):
    """The one LCWRA element can be included for the other (reg. 27(4)), so the
    award keeps both: £209.34 x 12 = £2,512.08, as on main."""
    people = family({**REPORTS, **LIMITED, "age": ages[0]}, {**LIMITED, "age": ages[1]})
    for result in in_every_order(
        people, [HOLDER, "uc_carer_element"], family=SAME_PERSON
    ):
        assert holders(result) == ["first"]
        assert result["uc_carer_element"] == pytest.approx(2_512.08, abs=0.01)


def test_where_either_could_have_the_allowance_the_order_does_not_decide():
    """Both would claim, and the couple may elect either. The one without pay
    holds the element, so the family gets the childcare in both orders. On so low
    an income it has £1,691 of the targeted hours too, which come first, so
    £5,893.80 - £1,691 = £4,202.80. On main it was £0 with the apprentice first."""
    claims = {"would_claim_carers_allowance": True}
    people = family(
        {**claims, **APPRENTICE, "employment_income_before_lsr": 8_000}, claims, 3
    )
    for result in in_every_order(people, [HOLDER, HOURS], family=SAME_PERSON):
        assert holders(result) == ["second"]
        assert result[HOURS] == pytest.approx(AGED_3 - 1_691, abs=0.5)


def test_an_assumed_shared_person_takes_no_element_away():
    """Nobody said that both care for the same child, and the default can't
    know, so the partner keeps the element: £2,512.08, as on main."""
    people = family({**REPORTS, **LIMITED}, {})
    for result in in_every_order(people, [HOLDER, "uc_carer_element"]):
        assert holders(result) == ["second"]
        assert result["uc_carer_element"] == pytest.approx(2_512.08, abs=0.01)


@pytest.mark.parametrize(
    "entered",
    [
        {"carers_allowance": 4_495.40},
        {"carers_allowance_pre_overlap": 4_495.40},
        {"is_entitled_to_carer_benefit": True},
    ],
)
def test_an_entered_award_counts_like_a_reported_one(entered):
    """£0 for the partner, against £2,512.08 on main."""
    nothing = {name: 0 for name in entered}
    people = family({**entered, **LIMITED}, nothing)
    for name in ("disabled", "toddler"):
        people[name].update(nothing)
    for result in in_every_order(people, [HOLDER], family=SAME_PERSON):
        assert holders(result) == []


@pytest.mark.parametrize("year, held", [(2015, ["second"]), (2016, [])])
def test_the_allowance_kept_it_from_a_partner_only_from_november_2015(year, held):
    """The rule began on 3 November 2015 (SI 2015/1754), after the model reads
    2015-16. £150.39 x 12 = £1,804.68 in that year."""
    people = family({**REPORTS, **LIMITED}, {})
    for result in in_every_order(
        people, [HOLDER, "uc_carer_element"], year, family=SAME_PERSON
    ):
        assert holders(result) == held
        expected = 1_804.68 if held else 0
        assert result["uc_carer_element"] == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("ages", [(35, 35), (40, 35), (30, 35)])
def test_where_both_report_the_allowance_the_one_who_can_holds_it(ages):
    """The first has the LCWRA element. The second's allowance is entered too,
    so the couple can elect them: £209.34 x 12 = £2,512.08, as on main."""
    people = family({**REPORTS, **LIMITED, "age": ages[0]}, {**REPORTS, "age": ages[1]})
    for result in in_every_order(
        people, [HOLDER, "uc_carer_element"], family=SAME_PERSON
    ):
        assert holders(result) == ["second"]
        assert result["uc_carer_element"] == pytest.approx(2_512.08, abs=0.01)


def test_a_partner_whom_the_model_pays_the_allowance_keeps_the_element():
    """2030-31, when the allowance starts to taper with pay. The first reports it
    on £13,500, but the other's is larger, so the model pays that one, and the
    element goes with it, as on main."""
    people = family(
        {**REPORTS, **LIMITED, "age": 40, "employment_income_before_lsr": 13_500},
        {"would_claim_carers_allowance": True},
    )
    names = [HOLDER, "carers_allowance", "uc_carer_element"]
    for result in in_every_order(people, names, 2030, family=SAME_PERSON):
        assert result["carers_allowance"]["first"] == 0
        assert result["carers_allowance"]["second"] > 0
        assert holders(result) == ["second"]
        assert result["uc_carer_element"] > 0
