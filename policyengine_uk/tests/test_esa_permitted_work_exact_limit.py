"""Earnings that add up to exactly a permitted work limit are within it.

Work is exempt where the earnings in a week "do not exceed" the limit (ESA Regs
2008 reg. 45(2) and (4)). The higher limit is 16 hours at the national living
wage, rounded up to the next 50p. Pay and profit that add up to exactly 52 weeks
of it could come out a fraction of a penny a week above it.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def simulate(year, families, reform=None):
    """Separate households in one simulation. A family is its members' inputs,
    its benefit unit's and its household's."""
    people, benunits, households = {}, {}, {}

    def dated(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    for number, (members, benunit, household) in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            people[name] = dated({"age": 40, **member})
        benunits[f"benunit_{number}"] = {"members": names, **dated(benunit)}
        households[f"household_{number}"] = {
            "members": names,
            **dated({"region": "LONDON", **household}),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def of_first_members(simulation, variable, year, families):
    values = np.asarray(simulation.calculate(variable, year))
    return values[np.cumsum([0] + [len(family[0]) for family in families[:-1]])]


WORKING = "esa_income_claimant_remunerative_work"
# 16 x £7.20 = £115.20, so £115.50; 16 x £8.21 = £131.36, so £131.50; 16 x
# £10.42 = £166.72, so £167; 16 x £12.71 = £203.36, so £203.50.
HIGHER_LIMIT = {2016: 115.50, 2019: 131.50, 2023: 167.00, 2026: 203.50}
NATIONS = ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def worker(pay_pence, profit_pence, hours=10, **inputs):
    return {
        "weekly_hours": hours,
        "employment_income": pay_pence / 100,
        "self_employment_income": profit_pence / 100,
        **inputs,
    }


def pay_and_profit(pence, count):
    # Profit stays under £5,000 a year, below the Class 2 threshold, so nothing
    # is deducted from it. Nor is tax or Class 1 due on this pay.
    for step in range(count):
        profit = min(pence, 500_000) * (step * 37 % 101) // 101
        yield pence - profit, profit


@pytest.mark.parametrize("year", sorted(HIGHER_LIMIT))
def test_earnings_of_exactly_the_higher_limit_are_exempt(year):
    families, expected = [], []
    year_pence = round(HIGHER_LIMIT[year] * 100) * 52
    # Reg 3(a) disregards fractions until the first whole weekly penny.
    for pence, working in ((-1, False), (0, False), (51, False), (52, True)):
        for number, parts in enumerate(pay_and_profit(year_pence + pence, 60)):
            families.append(([worker(*parts)], {}, {"region": NATIONS[number % 4]}))
            expected.append(working)
    simulation = simulate(year, families)
    result = of_first_members(simulation, WORKING, year, families)
    np.testing.assert_array_equal(result, expected)


def test_the_case_in_the_issue_and_the_lower_limit():
    families = [
        # £2,328.10 + £8,253.90 = £10,582.00, 52 weeks of £203.50.
        ([worker(232_810, 825_390)], {}, {}),
        ([worker(232_810, 825_441)], {}, {}),
        ([worker(232_810, 825_442)], {}, {}),
        # At 16 hours or more only the £20 a week limit is left: £1,040 a year.
        ([worker(33_333, 70_667, hours=20)], {}, {}),
        ([worker(33_333, 70_718, hours=20)], {}, {}),
        ([worker(33_333, 70_719, hours=20)], {}, {}),
        ([worker(232_810, 825_390, hours=16)], {}, {}),
        # A loss counts as nil, so the pay alone is at the limit.
        ([worker(1_058_200, -300_000)], {}, {}),
        ([worker(1_058_251, -300_000)], {}, {}),
        ([worker(1_058_252, -300_000)], {}, {}),
        ([worker(0, 0)], {}, {}),
        # A partner's earnings are not the claimant's.
        ([worker(232_810, 825_390), worker(900_000, 0)], {}, {}),
    ]
    simulation = simulate(2026, families)
    result = of_first_members(simulation, WORKING, 2026, families)
    # Equality and 51p over pass, 52p over fails under reg 3(a).
    boundary = [False, False, True]
    expected = boundary + boundary + [True] + boundary + [False, False]
    np.testing.assert_array_equal(result, expected)


def test_a_reformed_wage_moves_the_exact_limit():
    # 16 x £13 = £208 a week, £10,816 a year.
    reform = Reform.from_dict(
        {
            "gov.hmrc.minimum_wage.non_apprentice[4].amount": {
                "2026-01-01.2027-12-31": 13
            }
        },
        country_id="uk",
    )
    families, expected = [], []
    # Reg 3(a) still disregards 51p / 52 after the wage reform.
    for pence, working in ((1_081_600, False), (1_081_651, False), (1_081_652, True)):
        for parts in pay_and_profit(pence, 60):
            families.append(([worker(*parts)], {}, {}))
            expected.append(working)
    simulation = simulate(2026, families, reform)
    result = of_first_members(simulation, WORKING, 2026, families)
    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize(
    "year,director,pay,pension,limit",
    [
        # Directors: £49.956 -> £49.96 and £139.2662 -> £139.27.
        (2023, True, 13_004.40, 8_540.88, 167),
        (2022, True, 13_002, 9_744.66, 152),
        # Regs 11–12: 13.25% of £1,083.50 less £823 then £1,048.
        (
            2022,
            False,
            13_002,
            9_195.92,
            (13_002 - 86.40 - 3 * 34.52 - 9 * 4.70 - 4_597.96) / 52,
        ),
        # Halfpennies round down: £3 x 11.5% = £0.345 annually.
        (2023, True, 12_573, 7_777.32, 167),
        # (9,952 / 12 - 823) x 13.25% -> £0.84, nil from July.
        (2022, False, 9_952, 4_077.04, (9_952 - 3 * 0.84 - 2_038.52) / 52),
    ],
)
def test_class_1_at_permitted_work_limit(year, director, pay, pension, limit):
    families = []
    for difference, hours in [(-1, 15), (0, 15), (1, 15), (0, 16)]:
        name = (
            "personal_pension_contributions"
            if year == 2022
            else "employee_pension_contributions"
        )
        member = {
            "employment_income": pay,
            "is_full_year_category_a_director": director,
            "hours_worked": hours * 52,
            "esa_income_reported": 5_000,
            name: pension - difference * 1.04,
        }
        families.append(([member], {"would_claim_uc": False}, {}))
    sim = simulate(year, families)
    # Both ordinary employees exceed £152 even at the lowest earnings.
    awards = [5000, 5000, 0, 0] if director else [0, 0, 0, 0]
    np.testing.assert_array_equal(sim.calculate("esa_income", year), awards)
    np.testing.assert_allclose(
        sim.calculate("esa_exempt_work_earnings", year),
        [limit - 0.01, limit, limit + 0.01, limit],
        rtol=0,
        atol=0.00001,
    )
