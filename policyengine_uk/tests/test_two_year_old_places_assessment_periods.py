"""Universal Credit parents' two-year-old places, by assessment period.

SI 2014/2147 reg. 1(4) to (6): a child qualifies where the parent's earned
income was no more than £1,283.34 in the assessment period before the request,
or else £2,566.67 in the latest two together, or else £3,850 in the latest
three, if the parent had those periods. A couple's incomes are combined.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

MET = "meets_universal_credit_criteria_for_targeted_childcare_entitlement"
PLACE = "targeted_childcare_entitlement"
WORKING_PARENT_HOURS = "extended_childcare_entitlement"
PERIODS = [
    f"targeted_childcare_earned_income_{period}_assessment_period"
    for period in ("latest", "second_latest", "third_latest")
]
# Earned income of £12,000 in the year, under £15,400. Pay of £20,000 leaves
# £17,919.60 after tax and National Insurance in 2026-27, over it.
UNDER, OVER = [12_000], [20_000]


def simulate(families, year=2026, regions=None, reform=None):
    """One simulation of many households, each a list of families: the parents'
    pay, and earned income in the latest assessment periods."""
    people, benunits, households = {}, {}, {}
    for h, units in enumerate(families):
        members = []
        for b, (pay, amounts) in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(pay) + 1)]
            for name, amount in zip(names, pay):
                people[name] = {
                    "age": {year: 30},
                    "employment_income": {year: amount},
                }
            # Aged two at the start of each of the year's three terms.
            people[names[-1]] = {
                "age": {year: 2},
                "date_of_birth": {year: (year - 2) * 10_000 + 115},
            }
            benunits[f"b{h}_{b}"] = {
                "members": names,
                **{name: {year: v} for name, v in zip(PERIODS, amounts)},
            }
            members += names
        households[f"h{h}"] = {
            "members": members,
            "region": {year: regions[h] if regions else "LONDON"},
            "rent": {year: 12_000},
            "tenure_type": {year: "RENT_PRIVATELY"},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def childcare(simulation):
    """Each family's two-year-old place, and its working parent hours."""
    return [
        np.asarray(simulation.calculate(variable, 2026, map_to="benunit"))
        for variable in (PLACE, WORKING_PARENT_HOURS)
    ]


def test_a_couple_over_the_limit_in_all_three_tests():
    """£1,400 in each of the latest three periods: over £1,283.34, £2,800 over
    £2,566.67 and £4,200 over £3,850. The place is 570 hours at £8.90. With one
    parent out of work, the family has no working parent hours instead."""
    couple = [12_000, 0]
    families = [[(couple, (1_400, 1_400, 1_400))], [(couple, ())]]
    simulation = simulate(families)
    assert simulation.calculate(MET, 2026).tolist() == [False, True]
    place, working = childcare(simulation)
    assert place == pytest.approx([0, 5_073], abs=0.01)
    assert working == pytest.approx([0, 0])


def test_a_couple_whose_earnings_fell():
    """£17,919.60 in the year, but £1,000 in the latest period."""
    couple = [20_000, 0]
    families = [[(couple, (1_000, 1_600, 1_600))], [(couple, ())]]
    simulation = simulate(families)
    assert simulation.calculate(MET, 2026).tolist() == [True, False]
    place, working = childcare(simulation)
    assert place == pytest.approx([5_073, 0], abs=0.01)
    assert working == pytest.approx([0, 0])


def test_a_working_lone_parent_has_the_same_hours_either_way():
    """Pay of £12,000 is over the working parent minimum, so the child has 30
    hours whether or not 15 of them are the two-year-old's place."""
    families = [[(UNDER, (1_400, 1_400, 1_400))], [(UNDER, ())]]
    place, working = childcare(simulate(families))
    assert place == pytest.approx([0, 5_073], abs=0.01)
    assert working == pytest.approx([10_146, 5_073], abs=0.01)


CASES = [
    # The latest period alone.
    ((0,), True),
    ((1_283.34,), True),
    ((1_283.35,), False),
    ((1_283.34, 9_000, 9_000), True),
    # The latest two together.
    ((1_283.35, 1_283.32), True),
    ((1_283.35, 1_283.33), False),
    ((2_566.67, 0), True),
    ((2_566.68, 0), False),
    ((1_400, 1_166.67, 9_000), True),
    # The latest three together.
    ((1_400, 1_400, 1_050), True),
    ((1_400, 1_400, 1_050.01), False),
    ((3_850, 0, 0), True),
    ((3_850.01, 0, 0), False),
    # No earlier period, or none before a missing one.
    ((1_400, -1), False),
    ((1_400, -1, 0), False),
    ((1_400, 1_400, -1), False),
]


@pytest.mark.parametrize("year", range(2018, 2027))
def test_each_limit_to_the_penny_whatever_the_year_brought(year):
    families = [[(pay, amounts)] for pay in (UNDER, OVER) for amounts, _ in CASES]
    met = simulate(families, year).calculate(MET, year)
    np.testing.assert_array_equal(met, [within for _, within in CASES] * 2)


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_reports_change_nothing_before_the_limits_began(year):
    amounts = [(), (0,), (1_400, 1_400, 1_400)]
    families = [[(pay, a)] for pay in (UNDER, OVER) for a in amounts]
    met = simulate(families, year).calculate(MET, year)
    # SI 2013/650 art. 2: all six receive UC, so both pay levels qualify
    # with or without a report until SI 2018/146 introduces the limits.
    np.testing.assert_array_equal(met, [True] * 6)


def test_without_the_latest_period_the_year_is_tested():
    amounts = [(), (-1,), (-1, 0, 0), (-500, 1, 1)]
    families = [[(pay, a)] for pay in (UNDER, OVER) for a in amounts]
    met = simulate(families).calculate(MET, 2026)
    np.testing.assert_array_equal(met, [True] * 4 + [False] * 4)


def test_couples_and_two_families_in_one_household():
    families = [
        # A couple's amounts are entered combined.
        [([6_000, 6_000], (1_283.34,))],
        [([6_000, 6_000], (1_283.35,))],
        # One family's report leaves the other's alone.
        [(UNDER, (1_400,)), (UNDER, ())],
        [(OVER, ()), (OVER, (1_000,))],
    ]
    met = simulate(families).calculate(MET, 2026)
    np.testing.assert_array_equal(met, [True, False, False, True, False, True])


def test_only_a_family_on_universal_credit_in_england_has_the_place():
    regions = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "LONDON"]
    families = [[(UNDER, (0,))]] * 4 + [[([90_000], (0,))]]
    simulation = simulate(families, regions=regions)
    assert simulation.calculate(MET, 2026).tolist() == [True] * 4 + [False]
    place = simulation.calculate(PLACE, 2026, map_to="benunit")
    assert np.asarray(place) == pytest.approx([5_073, 0, 0, 0, 0], abs=0.01)


def test_sums_of_exactly_the_limits_in_every_split():
    families, expected = [], []
    for step in range(60):
        first = 1_283_35 + step * 7_19
        second = 2_566_67 - first
        for penny in (0, 1):
            families.append([(UNDER, (first / 100, (second + penny) / 100))])
            expected.append(penny == 0)
        second = 1_283_35 + step * 3_07
        third = max(3_850_00 - first - second, 0)
        three = first + second + third
        families.append([(UNDER, (first / 100, second / 100, third / 100))])
        expected.append(three <= 3_850_00)
    met = simulate(families).calculate(MET, 2026)
    np.testing.assert_array_equal(met, expected)


def test_a_reformed_limit():
    limits = "gov.dfe.targeted_childcare_entitlement.income_limit.assessment_periods"
    reform = Reform.from_dict(
        {f"{limits}.latest": {"2026-01-01.2027-12-31": 1_400}}, country_id="uk"
    )
    families = [[(UNDER, (1_400,))], [(UNDER, (1_400.01,))]]
    met = simulate(families, reform=reform).calculate(MET, 2026)
    assert met.tolist() == [True, False]


def test_a_report_is_not_carried_into_the_next_year():
    simulation = simulate([[(UNDER, (1_400,))]], 2025)
    assert simulation.calculate(MET, 2025).tolist() == [False]
    for period in PERIODS:
        assert simulation.calculate(period, 2026).tolist() == [-1]
