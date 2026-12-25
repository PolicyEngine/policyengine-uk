"""Pay with a few pounds of Class 1 contributions beside a trading profit, within
a fiftieth of a penny a week of the point where the Carer's Allowance earnings
limit is passed. The expected excess is worked out here in exact fractions for
2024-25: no income tax, because the pension contributions take taxable pay below
the personal allowance, and Class 1 at 8% above £241.73 x 52."""

import math
import random
from fractions import Fraction

import numpy as np

from policyengine_uk import Simulation

YEAR = 2024
CARERS = 3_000


def test_a_few_pence_of_class_1_do_not_move_the_weekly_penny():
    rng = random.Random(5)
    people, expected = {}, []
    for i in range(CARERS):
        pay = rng.randrange(12_569_90, 12_620_00)
        profit = rng.randrange(600_00)
        class_1 = Fraction(8, 100) * max(
            0, Fraction(pay, 100) - Fraction("241.73") * 52
        )
        per_week = Fraction(profit, 100) * 7 / 365
        close = Fraction(151_01, 100) + Fraction(rng.randrange(-200, 201), 1_000_000)
        pension = round(200 * (Fraction(pay, 100) - class_1 - (close - per_week) * 52))
        weekly = (Fraction(pay, 100) - class_1 - Fraction(pension, 200)) / 52 + per_week
        expected.append(max(0, math.floor(weekly * 100) - 151_00))
        people[f"p{i}"] = {
            "age": {YEAR: 45},
            "care_hours": {YEAR: 40},
            "employment_income": {YEAR: pay / 100},
            "self_employment_income": {YEAR: profit / 100},
            "employee_pension_contributions": {YEAR: pension / 100},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"b{name}": {"members": [name]} for name in people},
            "households": {
                f"h{name}": {"members": [name], "region": {YEAR: "LONDON"}}
                for name in people
            },
        }
    )
    excess = simulation.calculate("carers_allowance_weekly_earnings_above_limit", YEAR)
    assert np.rint(np.asarray(excess, float) * 100).tolist() == expected
    assert set(expected) == {0, 1}
