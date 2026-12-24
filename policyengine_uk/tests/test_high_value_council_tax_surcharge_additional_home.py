"""An additional home keeps its 2026 band in later years, as a main home does.

The surcharge's bands are values in 2026. A value entered for 2026 grows with
house prices, and the bands are moved to the same year's prices, so the home
stays in the band its 2026 value puts it in (#2171).
"""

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


def from_situation(home, reform=None):
    people = {f"adult{i}": {"age": {2026: 40}} for i in range(len(VALUES))}
    households = {
        f"home{i}": {
            "members": [f"adult{i}"],
            **{name: {2026: values[i]} for name, values in home.items()},
        }
        for i in range(len(VALUES))
    }
    return Simulation(
        situation={"people": people, "households": households}, reform=reform
    )


def from_dataset(home, reform=None):
    ids = np.arange(1, len(VALUES) + 1)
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
            fiscal_year=2026,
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
        reform={
            HOUSE_PRICES: {
                f"{year}-01-01.{year}-12-31": level for year, level in path.items()
            }
        }
        if path
        else None,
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
