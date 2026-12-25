"""Throwaway: what the worked households give here."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset, filter_dataset
from policyengine_uk.tests.test_adopted_populations_export import (
    GDP_PER_HEAD,
    OBR_SAVINGS_INCOME_2022_2025,
    pensioner,
    set_model_value,
)


def test_print():
    lines = []

    def show(label, simulation):
        for name in ("state_pension", "savings_interest_income", "income_tax"):
            for year in (2023, 2024, 2025):
                try:
                    amount = np.asarray(simulation.calculate(name, year)).tolist()
                except Exception as error:
                    amount = f"{type(error).__name__}: {error}"[:100]
                lines.append(f"{label} {name} {year}: {amount}")

    donor = pensioner(1, OBR_SAVINGS_INCOME_2022_2025, state_pension_reported=5_967.0)
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    show("donor", donor)
    show("recipient", recipient)
    exported = UKSingleYearDataset.from_simulation(recipient, 2023)
    lines.append(f"columns {sorted(exported.person)} rule {exported.savings_income_projection}")
    show("reloaded", Simulation(dataset=exported))
    try:
        extract = filter_dataset(recipient, household_id=1, year=2023)
        lines.append(f"extract {extract.person.to_dict('list')}")
    except Exception as error:
        lines.append(f"extract {type(error).__name__}: {error}"[:200])
    lines.append(f"dataset households {recipient.dataset[2023].household['household_id'].tolist()}")
    set_model_value(donor, "adjusted_net_income", 2023, [50_000])
    recipient = pensioner(2, GDP_PER_HEAD)
    recipient.build_from_populations(donor.populations)
    exported = UKSingleYearDataset.from_simulation(recipient, 2023)
    lines.append(f"model value exported: {'adjusted_net_income' in exported.person}")
    raise AssertionError("\nE   ".join(["", *lines]))
