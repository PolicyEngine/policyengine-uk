"""Reported Armed Forces Independence Payment is carried forward by CPI.

The payment's weekly rate is set each year by order (S.I. 2011/517, article
24A(3)): £194.60 from 6 April 2026, substituted by S.I. 2026/272. A stored
amount must therefore rise in later years, as the other reported benefits do,
now that it counts in household income and government spending.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKSingleYearDataset

AFIP = "armed_forces_independence_payment"
CPI = parameters.gov.economic_assumptions.yoy_growth.obr.consumer_price_index


def test_a_stored_amount_grows_by_cpi_each_year():
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
                AFIP: [10_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": ["LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "rent": [0.0],
                "council_tax": [0.0],
            }
        ),
        fiscal_year=2024,
    )
    sim = Microsimulation(dataset=dataset)
    assert sim.calculate(AFIP, 2024).iloc[0] == pytest.approx(10_000)
    expected = 10_000.0 * np.prod([1 + CPI(str(year)) for year in range(2025, 2030)])
    assert expected > 10_000.0
    assert sim.calculate(AFIP, 2029).iloc[0] == pytest.approx(expected)


def test_a_supplied_amount_grows_by_cpi_in_a_later_year():
    sim = Simulation(
        situation={
            "people": {"veteran": {"age": {2024: 40}, AFIP: {2024: 10_000}}},
            "benunits": {"benunit": {"members": ["veteran"]}},
            "households": {"household": {"members": ["veteran"]}},
        }
    )
    assert sim.calculate(AFIP, 2024)[0] == pytest.approx(10_000)
    # The index holds five decimal places, so allow for its rounding.
    assert sim.calculate(AFIP, 2025)[0] == pytest.approx(
        10_000 * (1 + CPI("2025")), rel=1e-4
    )
