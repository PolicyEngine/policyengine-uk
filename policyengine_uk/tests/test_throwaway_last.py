"""Throwaway: what the descriptions say of limits and of the trader."""

import warnings

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_adopted_populations_export import (
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025,
    pensioner,
)
from policyengine_uk.tests.test_trading_allowance_claim_status_data_year import traders


def test_print():
    lines = []
    donor = Simulation(dataset=traders(2025))
    recipient = Simulation(situation={"people": {"a": {"age": {2026: 40}}}})
    recipient.build_from_populations(donor.populations)
    for name in ("trading_allowance_deduction", "income_tax", "national_insurance"):
        for year in (2026, 2027):
            lines.append(f"trader {name} {year}: {recipient.calculate(name, year).tolist()}")

    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025)
    donor.set_input("hours_worked", 2024, [520])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    for each in (donor, recipient):
        for year in (2024, 2025):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                exported = UKSingleYearDataset.from_simulation(each, year)
            told = [str(w.message)[:60] for w in caught if "Left" in w.category.__name__]
            lines.append(f"later {year}: {'hours_worked' in exported.person} {told}")

    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025)
    donor.set_input("uc_LCWRA_element", 2023, [1_200])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    for each in (donor, recipient):
        exported = UKSingleYearDataset.from_simulation(each, 2026)
        lines.append(f"element 2026: {exported.benunit.to_dict('list')}")

    off = {"gov.contrib.policyengine.disable_simulated_benefits": True}
    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD, reform=off)
    recipient.build_from_populations(donor.populations)
    fresh = pensioner(
        1, OBR_SAVINGS_INCOME_2022_2025, reform=off, state_pension_reported=5_967.0
    )
    for name in ("state_pension", "pension_credit", "housing_benefit", "household_net_income"):
        lines.append(
            f"benefits off {name}: taken {np.asarray(recipient.calculate(name, 2025))}, "
            f"new {np.asarray(fresh.calculate(name, 2025))}, "
            f"donor {np.asarray(donor.calculate(name, 2025))}"
        )
    raise AssertionError("\nE   ".join(["", *lines]))
