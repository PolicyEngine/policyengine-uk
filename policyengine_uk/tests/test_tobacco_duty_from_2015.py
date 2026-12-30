"""Tobacco duty in every year from 2015-16 (#3356).

Rates are read from Tobacco Products Duty Act 1979, Schedule 1, as each
Finance Act (and SI 2020/1256) left it. A model year runs from 6 April to
5 April, with smoking spread evenly over it.
"""

from datetime import datetime

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

# Start; pounds per 1,000 cigarettes, minimum per 1,000; pounds per kilogram of
# cigars, hand-rolling, other smoking and chewing tobacco, tobacco for heating.
RATES = [
    ("2015-03-18T18:00", 189.49, 0, 236.37, 185.74, 103.91, 0),
    ("2016-03-16T18:00", 196.42, 0, 245.01, 198.10, 107.71, 0),
    ("2017-03-08T18:00", 207.99, 0, 259.44, 209.77, 114.06, 0),
    ("2017-05-20T00:00", 207.99, 268.63, 259.44, 209.77, 114.06, 0),
    ("2017-11-22T18:00", 217.23, 280.15, 270.96, 221.18, 119.13, 0),
    ("2018-10-29T18:00", 228.29, 293.95, 284.76, 234.65, 125.20, 0),
    ("2019-07-01T00:00", 228.29, 293.95, 284.76, 234.65, 125.20, 234.65),
    ("2020-03-11T18:00", 237.34, 305.23, 296.04, 253.33, 130.16, 243.95),
    ("2020-11-16T00:00", 244.78, 320.90, 305.32, 271.40, 134.24, 251.60),
    ("2021-10-27T18:00", 262.90, 347.86, 327.92, 302.34, 144.17, 270.22),
    ("2023-03-15T18:00", 294.72, 393.45, 367.61, 351.03, 161.62, 302.93),
    ("2023-11-22T18:00", 316.70, 422.80, 395.03, 412.32, 173.68, 325.53),
    ("2024-10-30T18:00", 334.58, 446.67, 417.33, 476.83, 183.49, 343.91),
    ("2025-11-26T18:00", 353.50, 471.93, 440.93, 503.80, 193.87, 363.36),
    ("2026-10-01T00:00", 394.09, 518.75, 508.12, 574.30, 248.07, 426.47),
]
YEARS = range(2015, 2027)
INPUTS = [
    "cigarettes_per_week",
    "cigarette_price_per_pack",
    "cigars_grams_per_week",
    "hand_rolling_tobacco_grams_per_week",
    "other_tobacco_grams_per_week",
    "heated_tobacco_grams_per_week",
]


def duties(year, rows, scenario=None, variable="tobacco_duty"):
    names = [f"h{i}" for i in range(len(rows))]
    groups = {name: {"members": [f"p{name}"]} for name in names}
    simulation = Simulation(
        situation={
            "people": {f"p{name}": {"age": {year: 40}} for name in names},
            "benunits": groups,
            "households": {
                name: {**groups[name], **{k: {year: v} for k, v in row.items()}}
                for name, row in zip(names, rows)
            },
        },
        scenario=scenario,
    )
    return simulation.calculate(variable, year).tolist()


def law(year, cigarettes=0, price=0, *grams):
    """The Schedule applied to each stretch of the year on its own."""
    start, end = datetime(year, 4, 6), datetime(year + 1, 4, 6)
    starts = [datetime.fromisoformat(row[0]) for row in RATES] + [datetime.max]
    total = 0
    for row, first, last in zip(RATES, starts, starts[1:]):
        share = max(min(last, end) - max(first, start), end - end) / (end - start)
        _, specific, minimum, *per_kilogram = row
        each = max(specific / 1_000 + 0.165 * price / 20, minimum / 1_000)
        weight = sum(rate * g / 1_000 for rate, g in zip(per_kilogram, grams))
        total += share * 52 * (cigarettes * each + weight)
    return total


def test_seventy_cigarettes_a_week_in_2019():
    """20 for £10: 31.079p each for 340.75 days, then 31.984p for 25.25."""
    expected = 3_640 * (0.31079 * 340.75 + 0.31984 * 25.25) / 366
    assert expected == pytest.approx(1_133.55, abs=0.005)
    row = {"cigarettes_per_week": 70, "cigarette_price_per_pack": 10}
    assert duties(2019, [row, {}]) == pytest.approx([1_133.55, 0], abs=0.005)


def test_minimum_duty_began_on_20_may_2017():
    """100 a week at £5 for 20, so 4.125p of duty on the price.

    2016-17: 23.767p each to 6pm on 8 March 2017 (336.75 days), then 24.924p.
    2017-18: 24.924p for 44 days, then the 26.863p minimum for 186.75 days,
    then the 28.015p minimum for 134.25 days.
    """
    row = {"cigarettes_per_week": 100, "cigarette_price_per_pack": 5}
    before = 5_200 * (0.23767 * 336.75 + 0.24924 * 28.25) / 365
    after = 5_200 * (0.24924 * 44 + 0.26863 * 186.75 + 0.28015 * 134.25) / 365
    assert duties(2016, [row]) == pytest.approx([before], abs=0.005)
    assert duties(2017, [row]) == pytest.approx([after], abs=0.005)


def test_heated_tobacco_has_a_rate_from_1_july_2019():
    row = {"heated_tobacco_grams_per_week": 1_000}
    assert duties(2018, [row]) == [0]
    expected = 52 * (234.65 * (340.75 - 86) + 243.95 * 25.25) / 366
    assert duties(2019, [row]) == pytest.approx([expected], abs=0.01)


@pytest.mark.parametrize("year", YEARS)
def test_drawn_households_match_the_act(year):
    rng = np.random.default_rng(year)
    rows = [
        [
            int(rng.choice([0, 1, 70, 280])),
            float(rng.choice([0, 5, 8.5, 9.99, 12, 14.5, 20])),
            *(float(g) for g in rng.choice([0, 0, 12.5, 50, 1_000], 4)),
        ]
        for _ in range(100)
    ]
    actual = duties(year, [dict(zip(INPUTS, row)) for row in rows])
    assert actual == pytest.approx([law(year, *row) for row in rows], rel=1e-5)


@pytest.mark.parametrize("year", YEARS)
def test_minimum_binds_only_below_its_price(year):
    """Duty never falls as the price rises, and has no cliff where it binds."""
    prices = np.arange(0, 20, 0.1)
    rows = [
        {"cigarettes_per_week": 20, "cigarette_price_per_pack": float(price)}
        for price in prices
    ]
    steps = np.diff(duties(year, rows))
    # 10p on a pack adds at most 1.65p of duty to each of 52 packs.
    assert (steps >= -1e-3).all() and (steps <= 52 * 0.0165 + 1e-3).all()


def test_negative_amounts_pay_nothing():
    row = {name: -10 for name in INPUTS}
    assert duties(2016, [row]) == [0]


def test_a_second_family_and_each_nation():
    year = 2018
    people = ["head", "partner", "lodger"]
    for region in ("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        simulation = Simulation(
            situation={
                "people": {name: {"age": {year: 40}} for name in people},
                "benunits": {
                    "couple": {"members": ["head", "partner"]},
                    "lodger": {"members": ["lodger"]},
                },
                "households": {
                    "home": {
                        "members": people,
                        "region": {year: region},
                        "cigars_grams_per_week": {year: 1_000},
                    }
                },
            }
        )
        expected = 52 * (270.96 * 206.75 + 284.76 * 158.25) / 365
        actual = simulation.calculate("tobacco_duty", year).tolist()
        assert actual == pytest.approx([expected], abs=0.01)


def test_reform_of_an_earlier_year_applies_to_that_year_only():
    scenario = Scenario(
        parameter_changes={"gov.hmrc.tobacco_duty.rates.cigars": {"2018": 100}}
    )
    row = {"cigars_grams_per_week": 1_000}
    assert duties(2018, [row], scenario) == pytest.approx([5_200])
    assert duties(2017, [row], scenario) == pytest.approx(duties(2017, [row]))
    assert duties(2019, [row], scenario) == pytest.approx(duties(2019, [row]))


def test_household_tax_includes_the_duty():
    row = {"cigarettes_per_week": 70, "cigarette_price_per_pack": 10}
    with_duty, without = duties(2019, [row, {}], variable="household_tax")
    assert with_duty - without == pytest.approx(1_133.55, abs=0.01)
