"""Who a couple nominate as responsible carer does not depend on listing order.

The nomination sets the hours in the minimum income floor (UC Regs 2013 regs.
62, 86 and 88), so for partners with the same hours and age the order they were
entered used to decide the Universal Credit award (#3339).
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


# 2026-27, aged 21 or over: £12.71 an hour. For 35 hours a week, 23,132.20
# less tax of 2,112.44 and National Insurance of 633.73; for the 30 hours of a
# responsible carer, 19,827.60 less 1,451.52 and 435.46.
FULL_FLOOR = 20_386.03
CARER_FLOOR = 17_940.62
# Universal Credit is the couple's 666.97 and the child's 303.94 a month, 11,650.92 a
# year, less 55% of income over the work allowance of 8,520.
AWARD = "universal_credit"
NOMINEE = "uc_is_responsible_carer"
EARNED = "uc_individual_earned_income"


def family(first, second, child_age=4, **both):
    return {
        "first": {"age": 35, **COUPLE, **both, **first},
        "second": {"age": 35, **COUPLE, **both, **second},
        "child": {"age": child_age, **CHILD},
    }


def nominee(result):
    return [name for name, chosen in result[NOMINEE].items() if chosen]


def test_partner_without_a_business_is_nominated_whatever_the_order():
    # A baby: the nominee has no work-related requirements. The other partner
    # has a profit of 6,000, so the full floor applies.
    people = family({"self_employment_income": 6_000}, {}, child_age=0)
    for result in in_every_order(people, [NOMINEE, EARNED, AWARD]):
        assert nominee(result) == ["second"]
        assert result[EARNED]["first"] == pytest.approx(FULL_FLOOR, abs=0.01)
        # 11,650.92 - 55% x (20,386.03 - 8,520)
        assert result[AWARD] == pytest.approx(5_124.60, abs=0.02)


def test_employee_is_nominated_before_a_trader_with_the_same_hours():
    people = family(
        {"self_employment_income": 6_000},
        {"employment_income_before_lsr": 9_000},
        hours_worked=1_820,
    )
    for result in in_every_order(people, [NOMINEE, EARNED, AWARD]):
        assert nominee(result) == ["second"]
        assert result[EARNED]["first"] == pytest.approx(FULL_FLOOR, abs=0.01)
        # 11,650.92 - 55% x (20,386.03 + 9,000 - 8,520)
        assert result[AWARD] == pytest.approx(174.60, abs=0.02)


@pytest.mark.parametrize("smaller, larger", [(-2_000, 6_000), (6_000, -9_000), (1, 2)])
def test_the_smaller_business_is_nominated_when_both_trade(smaller, larger):
    people = family(
        {"self_employment_income": larger}, {"self_employment_income": smaller}
    )
    for result in in_every_order(people, [NOMINEE, EARNED]):
        assert nominee(result) == ["second"]
        assert result[EARNED]["first"] == pytest.approx(FULL_FLOOR, abs=0.01)
        assert result[EARNED]["second"] == pytest.approx(CARER_FLOOR, abs=0.01)


@pytest.mark.parametrize(
    "fact",
    [
        {"employment_income_before_lsr": 9_000},
        {"employment_income": 9_000},
        {"uc_limited_capability_for_WRA": True},
        {"uc_limited_capability_for_work": True},
        {"uc_is_in_startup_period": True},
        {"is_carer_for_benefits": True},
        {"uc_is_in_pregnancy_or_post_confinement_period": True},
        {"uc_is_student_with_no_work_related_requirements": True},
        {"uc_is_foster_parent_or_new_friend_or_family_carer": True},
    ],
    ids=lambda fact: next(iter(fact)),
)
def test_equal_profits_are_told_apart_by_work_and_the_floor(fact):
    trader = {"self_employment_income": 6_000}
    people = family({**trader, **fact}, trader, child_age=1)
    results = in_every_order(people, [NOMINEE, AWARD])
    assert all(nominee(result) == ["second"] for result in results)
    assert [r[AWARD] for r in results] == pytest.approx([results[0][AWARD]] * 3)


@pytest.mark.parametrize("child_age, childcare", [(1, 0), (2, 3_382)])
def test_the_only_foster_parent_may_leave_the_nomination_to_the_partner(
    child_age, childcare
):
    """Reg. 85: the only foster parent is responsible without a nomination.

    So the couple can nominate the partner for their own child, and no floor
    applies: 11,650.92 - 55% x (12,000 - 8,520) = 9,736.92.
    """
    foster = "uc_is_responsible_foster_parent_of_child_under_one"
    trader = {"self_employment_income": 6_000}
    targeted = "targeted_childcare_entitlement"
    people = family({**trader, foster: True}, trader, child_age=child_age)
    for result in in_every_order(people, [AWARD]):
        assert result[AWARD] == pytest.approx(5_124.60, abs=0.02)
    people["first"][NOMINEE] = False
    people["second"][NOMINEE] = True
    for result in in_every_order(people, [AWARD, targeted]):
        assert result[AWARD] == pytest.approx(9_736.92, abs=0.02)
        assert result[targeted]["child"] == pytest.approx(childcare, abs=0.01)


def test_a_marginal_rise_in_pay_does_not_move_the_nomination():
    # The head is nominated between two traders on equal pay. A higher wage
    # for the head must cost only the taper: 55% of pay under the allowance.
    trader = {"self_employment_income": 6_000, "employment_income_before_lsr": 1_000}
    people = family(
        {**trader, "is_benunit_head": False}, {**trader, "is_benunit_head": True}
    )
    people["child"]["is_benunit_head"] = False
    for result in in_every_order(people, ["marginal_tax_rate"]):
        assert 0 <= result["marginal_tax_rate"]["second"] <= 0.56


def test_partners_alike_in_everything_fall_back_on_the_family_head():
    people = family({"is_benunit_head": False}, {"is_benunit_head": True})
    people["child"]["is_benunit_head"] = False
    for result in in_every_order(people, [NOMINEE]):
        assert nominee(result) == ["second"]


def test_hours_and_then_age_still_come_first():
    trader = {"self_employment_income": 6_000}
    fewer_hours = family({**trader, "hours_worked": 1_819}, {"hours_worked": 1_820})
    elder = family({**trader, "age": 36}, {})
    for people in (fewer_hours, elder):
        for result in in_every_order(people, [NOMINEE]):
            assert nominee(result) == ["first"]


@pytest.mark.parametrize(
    "year, region",
    [
        (2015, "WALES"),
        (2018, "SCOTLAND"),
        (2021, "NORTHERN_IRELAND"),
        (2024, "LONDON"),
        (2029, "SOUTH_EAST"),
    ],
)
def test_award_is_the_same_in_every_order_across_years_and_nations(year, region):
    people = family({"self_employment_income": 6_000}, {}, child_age=0)
    results = in_every_order(people, [NOMINEE, AWARD], year, region)
    assert all(nominee(result) == ["second"] for result in results)
    assert results[0][AWARD] > 0
    assert [r[AWARD] for r in results] == pytest.approx([results[0][AWARD]] * 3)


def test_a_second_family_does_not_change_the_nomination():
    people = family({"self_employment_income": 6_000}, {}, child_age=0)
    people["lodger"] = {"age": 35, "is_claimant_or_partner": True}
    families = {"family": ["first", "second", "child"], "lodgers": ["lodger"]}
    for result in in_every_order(people, [NOMINEE, AWARD], families=families):
        assert nominee(result) == ["second"]
        assert result[AWARD] == pytest.approx(5_124.60, abs=0.02)


def test_a_reformed_taper_applies_to_the_same_floor_in_every_order():
    reform = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2026": 0.6}}
    people = family({"self_employment_income": 6_000}, {}, child_age=0)
    for result in in_every_order(people, [AWARD], reform=reform):
        # 11,650.92 - 60% x (20,386.03 - 8,520)
        assert result[AWARD] == pytest.approx(4_531.30, abs=0.02)


def test_a_household_head_counts_where_no_family_head_is_named():
    people = family({"is_household_head": False}, {"is_household_head": True})
    people["child"]["is_household_head"] = False
    for result in in_every_order(people, [NOMINEE]):
        assert nominee(result) == ["second"]


def test_the_one_with_more_expected_hours_is_nominated():
    # A baby, so the nominee has no floor. The other's threshold is 52 x 10 x
    # 12.71 = 6,609.20, and the couple's joint 12,000 is above it, so no floor
    # applies (reg. 62(3)). Nominating the other would leave one of 35 hours.
    trader = {"self_employment_income": 6_000}
    people = family(
        {**trader, "uc_expected_hours": 10, "is_household_head": True},
        {**trader, "uc_expected_hours": 35, "is_household_head": False},
        child_age=0,
    )
    people["child"]["is_household_head"] = False
    for result in in_every_order(people, [NOMINEE, EARNED, AWARD]):
        assert nominee(result) == ["second"]
        assert result[EARNED]["first"] == 6_000
        # 11,650.92 - 55% x (12,000 - 8,520)
        assert result[AWARD] == pytest.approx(9_736.92, abs=0.02)


ADOPTER = "uc_is_adopter_in_first_year"
FOSTER_PARENT_OF_BABY = "uc_is_responsible_foster_parent_of_child_under_one"
FOSTER_PARENT_OR_NEW_CARER = "uc_is_foster_parent_or_new_friend_or_family_carer"


@pytest.mark.parametrize(
    "fact, award",
    [
        # Reg. 89(1)(d) or (f): no requirements, so no threshold. The couple
        # count as earning the partner's 20,386.03 between them (reg. 62(3)):
        # 11,650.92 - 55% x (20,386.03 - 8,520).
        (ADOPTER, 5_124.60),
        (FOSTER_PARENT_OF_BABY, 5_124.60),
        # Reg. 91(2)(c) and (d) leave the nomination open. Neither has a floor.
        pytest.param(
            FOSTER_PARENT_OR_NEW_CARER, 9_736.92, id="combined-flag-keeps-default"
        ),
    ],
)
def test_the_partner_of_an_adopter_or_foster_parent_is_not_nominated_too(fact, award):
    # Only one joint claimant can be nominated (reg. 86(2)). The partner
    # has a 35-hour floor when the fact identifies the first claimant.
    trader = {"self_employment_income": 6_000}
    people = family({**trader, fact: True}, trader, child_age=1)
    for result in in_every_order(people, [NOMINEE, "uc_mif_applies", AWARD]):
        combined = fact == FOSTER_PARENT_OR_NEW_CARER
        assert nominee(result) == (["second"] if combined else ["first"])
        assert result["uc_mif_applies"] == {
            "first": 0,
            "second": int(not combined),
            "child": 0,
        }
        assert result[AWARD] == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize(
    "first_nominated, award", [(True, 1_824.60), (False, 9_736.92)]
)
def test_combined_flag_respects_the_entered_nomination(first_nominated, award):
    # A nominated new family carer adds a 16-hour threshold. Reg. 62 counts
    # £26,386.03 instead of £12,000. Capital at £6,000 gives no tariff income.
    trader = {"self_employment_income": 6_000}
    people = family(
        {**trader, FOSTER_PARENT_OR_NEW_CARER: True, NOMINEE: first_nominated},
        {**trader, NOMINEE: not first_nominated},
        child_age=1,
    )
    for result in in_every_order(
        people, [AWARD], family={"uc_reported_capital": 6_000}
    ):
        assert result[AWARD] == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("fact", [ADOPTER, FOSTER_PARENT_OF_BABY])
@pytest.mark.parametrize(
    "difference",
    [
        {"self_employment_income": 9_000},
        {"hours_worked": 1_820},
        {"age": 30},
        {"employment_income_before_lsr": 5_000},
    ],
    ids=lambda difference: next(iter(difference)),
)
def test_an_adopter_or_foster_parent_is_nominated_whatever_their_work(fact, difference):
    trader = {"self_employment_income": 6_000}
    people = family({**trader, **difference, fact: True}, trader)
    for result in in_every_order(people, [NOMINEE, "uc_expected_hours"]):
        assert nominee(result) == ["first"]
        assert result["uc_expected_hours"]["second"] == 35


@pytest.mark.parametrize(
    "year, region",
    [
        (2015, "WALES"),
        (2018, "SCOTLAND"),
        (2021, "NORTHERN_IRELAND"),
        (2024, "LONDON"),
        (2029, "SOUTH_EAST"),
    ],
)
def test_an_adopter_is_nominated_across_years_and_nations(year, region):
    trader = {"self_employment_income": 6_000}
    people = family({**trader, ADOPTER: True}, trader, child_age=1)
    results = in_every_order(people, [NOMINEE, "uc_mif_applies"], year, region)
    for result in results:
        assert nominee(result) == ["first"]
        assert result["uc_mif_applies"]["second"]


def test_two_foster_parents_are_told_apart_by_their_hours():
    trader = {"self_employment_income": 6_000, FOSTER_PARENT_OR_NEW_CARER: True}
    people = family({**trader, "hours_worked": 1_820}, {**trader, "hours_worked": 520})
    for result in in_every_order(people, [NOMINEE]):
        assert nominee(result) == ["second"]


def test_an_adopter_who_cannot_claim_is_not_nominated():
    # Reg. 3(3): the partner claims as a single person.
    trader = {"self_employment_income": 6_000}
    people = family({**trader, ADOPTER: True, "uc_is_ineligible_partner": True}, trader)
    for result in in_every_order(people, [NOMINEE]):
        assert nominee(result) == ["second"]


PREGNANCY = "uc_is_in_pregnancy_or_post_confinement_period"


def after_pregnancy(homes, reform=None, fact_year=2026, pay=None):
    """Run each couple both ways round, alongside the other families.

    `fact_year` is the year the fact is entered for. With `pay` the second parent
    is an employee instead of a trader.
    """
    situation = {"people": {}, "benunits": {}, "households": {}}
    for fact, child_age, profit in homes:
        defaults = {ADOPTER: False, FOSTER_PARENT_OF_BABY: False}
        if fact_year != 2026:
            defaults = {}
        people = family(defaults, defaults, child_age, self_employment_income=profit)
        for order in (list(people), ["second", "first", "child"]):
            key = str(len(situation["households"]))
            members = [name + key for name in order]
            for name in order:
                row = {k: {2026: v} for k, v in people[name].items()}
                if name == "first" and fact:
                    row[fact] = {fact_year: True}
                if name == "second":
                    row[PREGNANCY] = {2025: True}
                    if pay is not None:
                        row["self_employment_income"] = {2026: 0}
                        row["employment_income"] = {2026: pay}
                situation["people"][name + key] = row
            situation["benunits"][key] = {
                "members": members,
                "would_claim_uc": {2026: True},
            }
            situation["households"][key] = {
                "members": members,
                "region": {2026: "NORTH_WEST"},
                "rent": {2026: 0},
                "council_tax": {2026: 0},
            }
    return Simulation(situation=situation, reform=reform)


def test_settled_carer_after_pregnancy():
    sim = after_pregnancy(
        [(ADOPTER, 1, 6000), (FOSTER_PARENT_OF_BABY, 1, 6000), (None, 1, 6000)]
    )
    # Regs. 62 and 86: only the partner has a floor. Before penny rounding
    # it is 35 * 52 * 12.71 - 2112.44 - 633.732 = 20386.028.
    # 11650.92 - 55% of (20386.028 - 8520), or of (12000 - 8520)
    # where neither fact names a carer.
    assert sim.calculate(AWARD, 2026).tolist() == pytest.approx(
        [5124.6046] * 4 + [9736.9200] * 2, abs=0.001
    )


@pytest.mark.parametrize("pay,expected", [(None, 0.0000), (10_000, 969.5768)])
def test_nomination_of_an_earlier_year_stands(pay, expected):
    # Reg. 86(4): who adopted in 2025 stays the nominated carer. With a child of 8
    # that floor is 30 hours, £17,940.62, and the other parent's 35, £20,386.03.
    # Two traders: £38,326.65 leaves nothing. An employee has no floor but adds to
    # the couple's threshold (reg. 90(3)(a)), so the pay counts beside the first
    # parent's floor: £11,650.92 - 55% x (£17,940.624 + £10,000 - £8,520).
    sim = after_pregnancy([(ADOPTER, 8, 4000)], fact_year=2025, pay=pay)
    assert sim.calculate(AWARD, 2026).tolist() == pytest.approx(
        [expected] * 2, abs=0.001
    )


def test_reform_answers_pregnancy_for_the_award_year():
    from policyengine_core.reforms import Reform

    from policyengine_uk.model_api import YEAR, Person, Variable

    class uc_is_in_pregnancy_or_post_confinement_period(Variable):
        value_type = bool
        entity = Person
        definition_period = YEAR

        def formula_2026(person, period, parameters):
            return np.zeros(person.count, dtype=bool)

    class EndPregnancy(Reform):
        def apply(self):
            self.update_variable(uc_is_in_pregnancy_or_post_confinement_period)

    sim = after_pregnancy([(None, 8, 4000)], reform=EndPregnancy)
    # Regs. 62 and 88: 11650.92 - 55% of (38326.65 - 8520) is negative.
    assert sim.calculate(AWARD, 2026).tolist() == pytest.approx(
        [0.0000, 0.0000], abs=0.001
    )


def test_floor_after_pregnancy_at_income_and_age_boundaries():
    # A loss or profit indicates a trade. At zero the default is no trade.
    # Reg. 88: an unresolved nomination matters only below age 13.
    homes = [
        (fact, age, total / 2)
        for fact in (ADOPTER, None)
        for age in (12, 13, 14)
        for total in (-0.01, 0.00, 0.01, 8519.99, 8520.00, 8520.01)
    ]
    sim = after_pregnancy(homes)
    floors = sim.calculate("uc_mif_applies", 2026).reshape(-1, 2, 3)
    for (fact, age, profit), pair in zip(homes, floors):
        expected = profit != 0 and (fact == ADOPTER or age >= 13)
        assert pair[0, 1] == pair[1, 0] == expected
