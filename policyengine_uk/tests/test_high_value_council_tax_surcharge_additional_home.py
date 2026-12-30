"""An additional home keeps its 2026 band in later years, as a main home does.

The surcharge's bands are values in 2026. A value entered for 2026 grows with
house prices, and the bands are moved to the same year's prices, so the home
stays in the band its 2026 value puts it in (#2171).
"""

import math
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

# Each published threshold and £1 below it, with the 2028-29 charge.
CHARGE_BY_2026_VALUE = {
    1_999_999: 0,
    2_000_000: 2_500,
    2_499_999: 2_500,
    2_500_000: 3_500,
    3_499_999: 3_500,
    3_500_000: 5_000,
    4_999_999: 5_000,
    5_000_000: 7_500,
}
VALUES = np.array(list(CHARGE_BY_2026_VALUE), dtype=float)
CHARGES = np.array(list(CHARGE_BY_2026_VALUE.values()), dtype=float)


def from_situation(home, reform=None, year=2026):
    n = len(home["region"])
    people = {f"adult{i}": {"age": {year: 40}} for i in range(n)}
    households = {
        f"home{i}": {
            "members": [f"adult{i}"],
            **{name: {year: values[i]} for name, values in home.items()},
        }
        for i in range(n)
    }
    return Simulation(
        situation={"people": people, "households": households}, reform=reform
    )


def from_dataset(home, reform=None, year=2026):
    ids = np.arange(1, len(home["region"]) + 1)
    return Microsimulation(
        dataset=UKSingleYearDataset(
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_benunit_id": ids,
                    "person_household_id": ids,
                    "age": 40,
                    "employment_income": 0.0,
                }
            ),
            benunit=pd.DataFrame({"benunit_id": ids}),
            household=pd.DataFrame(
                {
                    "household_id": ids,
                    "household_weight": 1.0,
                    "rent": 0.0,
                    "council_tax": 0.0,
                    **home,
                }
            ),
            fiscal_year=year,
        ),
        reform=reform,
    )


@pytest.mark.parametrize("build", [from_situation, from_dataset])
def test_an_additional_home_keeps_its_2026_band(build):
    n = len(VALUES)
    values = [float(value) for value in VALUES]
    main = build(
        {
            "region": ["LONDON"] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "main_residence_value": values,
        }
    )
    # The household rents its main home in Wales, so only the additional home
    # can be charged.
    additional = build(
        {
            "region": ["WALES"] * n,
            "tenure_type": ["RENT_PRIVATELY"] * n,
            "additional_home_value": values,
            "additional_home_country": ["ENGLAND"] * n,
        }
    )
    surcharge = "high_value_council_tax_surcharge"
    np.testing.assert_array_equal(additional.calculate(surcharge, 2028), CHARGES)
    for year in [2028, 2029, 2032]:
        np.testing.assert_array_equal(
            additional.calculate(surcharge, year), main.calculate(surcharge, year)
        )


HOUSE_PRICES = "gov.economic_assumptions.indices.obr.house_prices"
# The second and third grow a 2026 value in steps that miss a band by a binary
# digit.
HOUSE_PRICE_PATHS = {
    "the model's own index": {},
    "1.40 in 2032 and 1.43 from 2033": {2032: 1.40, 2033: 1.43, 2034: 1.43, 2035: 1.43},
    "2.0 in 2028 and 0.1 more each year": {
        year: 2.0 + (year - 2028) / 10 for year in range(2028, 2036)
    },
}


def house_price_reform(path):
    levels = {f"{year}-01-01.{year}-12-31": level for year, level in path.items()}
    return {HOUSE_PRICES: levels} if path else None


@pytest.mark.parametrize(
    "path", list(HOUSE_PRICE_PATHS.values()), ids=HOUSE_PRICE_PATHS
)
@pytest.mark.parametrize("build", [from_situation, from_dataset])
@pytest.mark.parametrize("home", ["main", "additional"])
def test_a_home_keeps_its_2026_band_after_the_last_projected_year(home, build, path):
    # A dataset is projected to 2032, so Core grows its values from there.
    n = len(VALUES)
    # A penny below each threshold, in place of £1.
    values = [float(v) if v % 10 == 0 else v + 0.99 for v in VALUES]
    facts = (
        {
            "region": ["LONDON"] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "main_residence_value": values,
        }
        if home == "main"
        else {
            "region": ["WALES"] * n,
            "tenure_type": ["RENT_PRIVATELY"] * n,
            "additional_home_value": values,
            "additional_home_country": ["ENGLAND"] * n,
        }
    )
    simulation = build(
        facts,
        reform=house_price_reform(path),
    )
    # The published charges grow with the model's lagged CPI from 2028.
    cpi = simulation.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.lagged_cpi"
    )
    for year in [2028, 2032, 2033, 2034, 2035]:
        np.testing.assert_allclose(
            simulation.calculate("high_value_council_tax_surcharge", year),
            CHARGES * cpi(f"{year}-01-01") / cpi("2028-01-01"),
            rtol=0,
            atol=0.01,
            err_msg=str(year),
        )


THRESHOLDS = [2_000_000, 2_500_000, 3_500_000, 5_000_000]
BELOW_AND_AT = [(0, 2_500), (2_500, 3_500), (3_500, 5_000), (5_000, 7_500)]
CHARGE_YEARS = range(2028, 2036)
# Under the second, the first threshold in 2028 prices is £2,139,475.3900004.
# Under the third, thresholds are whole pounds in every year, so a home can be
# worth exactly a threshold whichever year its value is entered for.
PENNY_PATHS = {
    "the model's own index": {},
    "1.23774 in 2028": {2026: 1.15705, 2028: 1.23774},
    "round numbers": {
        2024: 0.9,
        2026: 1.0,
        2027: 1.06,
        2028: 1.1,
        2029: 1.13,
        2030: 1.2,
        2031: 1.26,
        2032: 1.4,
        2033: 1.43,
        2034: 1.46,
        2035: 1.51,
    },
}


@pytest.mark.parametrize("path", list(PENNY_PATHS.values()), ids=PENNY_PATHS)
@pytest.mark.parametrize(
    "build, entered",
    [(from_situation, year) for year in (2024, 2026, 2027, 2028, 2031, 2033, 2035)]
    + [(from_dataset, year) for year in (2024, 2026, 2028, 2032)],
)
def test_a_penny_decides_the_band_whichever_year_is_entered(build, entered, path):
    """The lowest whole pence at or above a threshold, and a penny less."""
    simulation = build(
        home_at_pennies(path, entered), house_price_reform(path), entered
    )
    assert_penny_bands(simulation, entered)


def test_an_amount_added_for_an_earlier_year_moves_no_band():
    """The later years of a dataset still come from the year it was given for."""
    path = PENNY_PATHS["round numbers"]
    home = home_at_pennies(path, 2028)
    simulation = from_dataset(home, house_price_reform(path), 2028)
    for name in ("main_residence_value", "additional_home_value"):
        simulation.set_input(name, 2026, np.zeros(len(home["region"])))
    assert_penny_bands(simulation, 2028)


@pytest.mark.parametrize("build", [from_situation, from_dataset])
@pytest.mark.parametrize("earlier_zero", [False, True])
def test_a_replaced_valuation_cannot_lower_the_threshold(build, earlier_zero):
    # £232,111,320,000,000 / 110,000,099 lies between these two pence.
    path = {2026: 1.10000099, 2027: 1.10000106, 2028: 1.16055660}
    values = [2_110_101.01, 2_110_101.02]
    home = {
        "region": ["LONDON"] * 4,
        "tenure_type": ["OWNED_OUTRIGHT"] * 4,
        "main_residence_value": values + [0.0, 0.0],
        "additional_home_value": [0.0, 0.0] + values,
        "additional_home_country": ["ENGLAND"] * 4,
    }
    simulation = build(home, house_price_reform(path), 2028)
    if earlier_zero:
        for name in ("main_residence_value", "additional_home_value"):
            simulation.set_input(name, 2027, np.zeros(4))
    np.testing.assert_array_equal(
        simulation.calculate("high_value_council_tax_surcharge", 2028),
        [0, 2_500, 0, 2_500],
    )


def assert_penny_bands(simulation, entered):
    parameters = simulation.tax_benefit_system.parameters
    cpi = parameters.get_child("gov.economic_assumptions.indices.obr.lagged_cpi")
    charges = np.array(BELOW_AND_AT, dtype=float).ravel()
    for year in CHARGE_YEARS:
        if year < entered:
            continue
        growth = cpi(f"{year}-01-01") / cpi("2028-01-01")
        np.testing.assert_allclose(
            simulation.calculate("high_value_council_tax_surcharge", year),
            np.tile(charges, 2) * growth,
            rtol=0,
            atol=0.01,
            err_msg=str(year),
        )


def home_at_pennies(path, entered):
    """Owned main homes, then additional homes, each side of each threshold."""
    index = Simulation(
        situation={"people": {"adult": {}}}, reform=house_price_reform(path)
    ).tax_benefit_system.parameters.get_child(HOUSE_PRICES)

    def level(year):
        return Fraction(str(index(f"{year}-01-01")))

    values = []
    for threshold in THRESHOLDS:
        pence = math.ceil(threshold * level(entered) / level(2026) * 100)
        values += [(pence - 1) / 100, pence / 100]
    n = len(values)
    return {
        "region": ["LONDON"] * n + ["WALES"] * n,
        "tenure_type": ["OWNED_OUTRIGHT"] * n + ["RENT_PRIVATELY"] * n,
        "main_residence_value": values + [0.0] * n,
        "additional_home_value": [0.0] * n + values,
        "additional_home_country": ["UNKNOWN"] * n + ["ENGLAND"] * n,
    }
