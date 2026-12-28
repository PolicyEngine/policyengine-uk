"""A held ESA amount does not identify its original payee in later years."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset


@pytest.mark.parametrize("start, expected", [(2023, 58.75), (2024, 59.75)])
@pytest.mark.parametrize("partner_report", [1200, 0])
def test_held_award_keeps_original_holders_component(start, expected, partner_report):
    year = start + 1
    home = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 1],
                "person_household_id": [1, 1],
                "age": [45, 42],
                "esa_income_reported": [0.0, 4000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["SCOTLAND"],
                "tenure_type": ["OWNED_OUTRIGHT"],
                "council_tax": [0.0],
                "rent": [0.0],
                "household_weight": [1.0],
            }
        ),
        fiscal_year=start,
    )
    switch = "gov.contrib.policyengine.disable_simulated_benefits"
    sim = Simulation(dataset=home, reform={switch: {"2025": True}})
    sim.set_input("esa_income_reported", year, np.array([partner_report, 0]))
    sim.set_input("esa_includes_support_component", year, np.array([False, True]))
    assert sim.calculate("claimant_or_partner_esa_income", year)[0] == pytest.approx(
        4000, abs=0.01
    )
    assert sim.calculate("winter_heating_payment", year)[0] == pytest.approx(
        expected, abs=0.01
    )
