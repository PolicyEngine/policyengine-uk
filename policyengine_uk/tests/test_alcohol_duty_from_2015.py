"""Alcohol duty in every year from 2015-16 (#3355).

To 31 July 2023: Alcoholic Liquor Duties Act 1979, ss. 5, 36, 37 and 62 and
Schedule 1. From 1 August 2023: Finance (No. 2) Act 2023, Schedules 7 and 8. Its
s. 44 and Schedule 6 restate the older definitions of each drink: cider ends below
8.5%, and a stronger one is made-wine. A model year runs from 6 April to 5 April,
with drinking spread evenly over it.
"""

from datetime import date

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

STARTS = [date(2015, 3, 23), date(2016, 3, 21), date(2017, 3, 13), date(2019, 2, 1)]
REFORM = date(2023, 8, 1)
# Pounds per litre of alcohol: spirits (and wine above 22%), beer to 2.8%, beer
# above, and the extra charge above 7.5%.
SPIRITS = [27.66, 27.66, 28.74, 28.74]
WEAK_BEER = [8.10, 8.10, 8.42, 8.42]
BEER = [18.37, 18.37, 19.08, 19.08]
STRONG_BEER = [5.48, 5.48, 5.69, 5.69]
# Pounds per hectolitre of drink.
CIDER = [38.87, 38.87, 40.38, 40.38]
CIDER_6_9_TO_7_5 = [38.87, 38.87, 40.38, 50.71]
CIDER_ABOVE_7_5 = [58.75, 58.75, 61.04, 61.04]
SPARKLING_CIDER_ABOVE_5_5 = [264.61, 268.99, 279.46, 288.10]
WINE_TO_4 = [84.21, 85.60, 88.93, 91.68]
WINE_TO_5_5 = [115.80, 117.72, 122.30, 126.08]
STILL_TO_15 = [273.31, 277.84, 288.65, 297.57]
SPARKLING_BELOW_8_5 = [264.61, 268.99, 279.46, 288.10]
SPARKLING_TO_15 = [350.07, 355.87, 369.72, 381.15]
WINE_TO_22 = [364.37, 370.41, 384.82, 396.72]
PRODUCTS = ["beer", "cider", "sparkling_cider", "wine", "spirits", "other_fermented"]


def old_law(product, percent, i, sparkling=0):
    """Pounds per 100 litres of drink under the 1979 Act's rate period i."""
    if percent <= 1.2:
        return 0
    if product == "beer" and percent <= 22:
        if percent <= 2.8:
            return percent * WEAK_BEER[i]
        return percent * (BEER[i] + (STRONG_BEER[i] if percent > 7.5 else 0))
    if product in ("beer", "spirits"):
        return percent * SPIRITS[i]
    if product == "cider" and percent < 8.5:
        if percent < 6.9:
            return CIDER[i]
        return (CIDER_6_9_TO_7_5 if percent <= 7.5 else CIDER_ABOVE_7_5)[i]
    if product == "cider":
        sparkling = 0
    if product == "sparkling_cider":
        sparkling = 1
        if percent < 8.5:
            return (CIDER if percent <= 5.5 else SPARKLING_CIDER_ABOVE_5_5)[i]
    if percent <= 4:
        return WINE_TO_4[i]
    if percent <= 5.5:
        return WINE_TO_5_5[i]
    if percent <= 15:
        fizz = SPARKLING_BELOW_8_5 if percent < 8.5 else SPARKLING_TO_15
        return STILL_TO_15[i] * (1 - sparkling) + fizz[i] * sparkling
    if percent <= 22:
        return WINE_TO_22[i]
    return percent * SPIRITS[i]


def new_law(product, percent):
    """Pounds per 100 litres from 1 August 2023 to 31 January 2025."""
    if percent <= 1.2:
        return 0
    if percent < 3.5:
        return percent * 9.27
    if percent < 8.5:
        low_cider = product == "cider" or (
            product == "sparkling_cider" and percent <= 5.5
        )
        return percent * (9.67 if low_cider else 21.01 if product == "beer" else 24.77)
    if product == "wine" and 11.5 <= percent <= 14.5:
        percent = 12.5
    return percent * (28.50 if percent <= 22 else 31.64)


def law(year, product, percent, sparkling=0):
    start, end = date(year, 4, 6), date(year + 1, 4, 6)
    bounds = [*STARTS, REFORM, date(2025, 2, 1)]
    total = 0
    for i, (first, last) in enumerate(zip(bounds, bounds[1:])):
        days = max((min(last, end) - max(first, start)).days, 0)
        amount = (
            old_law(product, percent, i, sparkling)
            if first < REFORM
            else new_law(product, percent)
        )
        total += amount * days / (end - start).days
    return total


def duties(year, rows, scenario=None, variable="alcohol_duty"):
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


def drink(product, percent, litres=100, sparkling=0):
    row = {f"{product}_litres": litres, f"{product}_abv": percent / 100}
    if product in ("wine", "other_fermented"):
        row[f"{product}_sparkling_share"] = sparkling
    return row


def test_beer_wine_and_spirits_in_2019():
    """100 x 4% x 19.08 + 0.5 hl x 297.57 + 5 x 40% x 28.74 = 282.59."""
    row = {
        **drink("beer", 4),
        **drink("wine", 12, litres=50),
        **drink("spirits", 40, litres=5),
    }
    assert duties(2019, [row, {}]) == pytest.approx([282.585, 0], abs=0.01)


# Pounds on 100 litres in 2022-23, when one set of rates ran all year.
IN_2022 = {
    "beer": {
        1.2: 0,
        1.3: 10.95,  # 1.3 x 8.42
        2.8: 23.58,
        2.9: 55.33,  # 2.9 x 19.08
        7.5: 143.10,
        7.6: 188.25,  # 7.6 x (19.08 + 5.69)
        22: 544.94,
        22.1: 635.15,  # 22.1 x 28.74
    },
    "cider": {
        1.2: 0,
        1.3: 40.38,
        6.8: 40.38,
        6.9: 50.71,
        7.5: 50.71,
        7.6: 61.04,
        8.4: 61.04,
        8.5: 297.57,  # Made-wine: not cider from here on.
        15.1: 396.72,
    },
    "sparkling_cider": {1.2: 0, 5.5: 40.38, 5.6: 288.10, 8.4: 288.10, 8.5: 381.15},
    "wine": {
        1.2: 0,
        4: 91.68,
        4.1: 126.08,
        5.5: 126.08,
        5.6: 297.57,
        15: 297.57,
        15.1: 396.72,
        22: 396.72,
        22.1: 635.15,
    },
    "spirits": {1.2: 0, 1.3: 37.36, 40: 1_149.60},
}


@pytest.mark.parametrize("product", IN_2022)
def test_each_side_of_every_strength_limit(product):
    expected = IN_2022[product]
    rows = [drink(product, percent) for percent in expected]
    assert duties(2022, rows) == pytest.approx(list(expected.values()), abs=0.01)


def test_sparkling_wine_has_its_own_rates_until_august_2023():
    rows = [
        drink("wine", 8.4, sparkling=1),
        drink("wine", 8.5, sparkling=1),
        drink("wine", 12, sparkling=0.5),
        drink("wine", 5.5, sparkling=1),
        drink("other_fermented", 12, sparkling=1),
    ]
    expected = [288.10, 381.15, (297.57 + 381.15) / 2, 126.08, 381.15]
    assert duties(2022, rows) == pytest.approx(expected, abs=0.01)
    still, sparkling = duties(2024, [drink("wine", 12), drink("wine", 12, 100, 1)])
    assert still == sparkling > 0


def test_2023_is_split_on_1_august():
    """117 days of 366 under the 1979 Act, then 249 under the 2023 Act."""
    rows = [drink("beer", 5), drink("wine", 13), drink("cider", 5)]
    expected = [
        (5 * 19.08 * 117 + 5 * 21.01 * 249) / 366,
        (297.57 * 117 + 12.5 * 28.50 * 249) / 366,
        (40.38 * 117 + 5 * 9.67 * 249) / 366,
    ]
    assert duties(2023, rows) == pytest.approx(expected, abs=0.01)


def test_no_draught_relief_before_august_2023():
    row = drink("beer", 5)
    draught = {**row, "beer_draught_share": 1}
    full, relieved = duties(2022, [row, draught])
    assert full == relieved == pytest.approx(95.40, abs=0.01)
    full, relieved = duties(2023, [row, draught])
    # 249 days at 19.08 and not 21.01 a litre of alcohol.
    assert full - relieved == pytest.approx(5 * 1.93 * 249 / 366, abs=0.01)


@pytest.mark.parametrize("year", range(2015, 2024))
def test_drawn_drinks_match_the_acts(year):
    rng = np.random.default_rng(year)
    limits = [1.2, 2.8, 3.5, 4, 5.5, 6.9, 7.5, 8.5, 11.5, 14.5, 15, 22]
    rows, expected = [], []
    for _ in range(150):
        product = str(rng.choice(PRODUCTS))
        exact = rng.random() < 0.4
        percent = float(rng.choice(limits) if exact else round(rng.uniform(0.5, 45), 1))
        sparkling = float(rng.choice([0, 0.25, 1]))
        litres = float(rng.choice([0, 1, 75, 400]))
        rows.append(drink(product, percent, litres, sparkling))
        expected.append(law(year, product, percent, sparkling) * litres / 100)
    assert duties(year, rows) == pytest.approx(expected, rel=1e-5, abs=1e-3)


def test_negative_litres_pay_nothing():
    rows = [drink(product, 5, litres=-10) for product in PRODUCTS]
    assert duties(2016, rows) == [0] * 6


def test_a_second_family_and_each_nation():
    year = 2016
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
                        "beer_litres": {year: 100},
                        "beer_abv": {year: 0.05},
                    }
                },
            }
        )
        # 341 days at 18.37 and 24 at 19.08 a litre of alcohol.
        expected = 5 * (18.37 * 341 + 19.08 * 24) / 365
        actual = simulation.calculate("alcohol_duty", year).tolist()
        assert actual == pytest.approx([expected], abs=0.01)


def test_reform_of_an_earlier_year_applies_to_that_year_only():
    path = "gov.hmrc.alcohol_duty.rates_before_august_2023.general_beer"
    scenario = Scenario(parameter_changes={path: {"2020": 10}})
    row = drink("beer", 5)
    assert duties(2020, [row], scenario) == pytest.approx([50])
    assert duties(2019, [row], scenario) == pytest.approx([95.40])
    assert duties(2021, [row], scenario) == pytest.approx([95.40])


def test_household_tax_includes_the_duty():
    with_duty, without = duties(2019, [drink("beer", 5), {}], variable="household_tax")
    assert with_duty - without == pytest.approx(95.40, abs=0.01)
