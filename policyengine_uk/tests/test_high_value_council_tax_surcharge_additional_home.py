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


def from_situation(home):
    people = {f"adult{i}": {"age": {2026: 40}} for i in range(len(VALUES))}
    households = {
        f"home{i}": {
            "members": [f"adult{i}"],
            **{name: {2026: values[i]} for name, values in home.items()},
        }
        for i in range(len(VALUES))
    }
    return Simulation(situation={"people": people, "households": households})


def from_dataset(home):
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
        )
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
