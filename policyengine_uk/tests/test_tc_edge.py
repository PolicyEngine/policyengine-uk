"""Throwaway look at a few made-up pensioners. Not for merging."""

import pytest

from policyengine_uk import Simulation

OUT = ["pension_credit", "working_tax_credit", "tv_licence", "winter_fuel_payment"]
OUT += ["housing_benefit", "council_tax_reduction", "cost_of_living_support_payment"]
OUT += ["household_net_income"]


def test_edge():
    lines = []
    for year, incomes in {2024: (7880, 7889, 7892, 7894, 7900), 2023: None}.items():
        if incomes is None:
            incomes = [6900 + 25 * k for k in range(24)]
        for income in incomes:
            person = {
                "age": 77,
                "weekly_hours": 30,
                "working_tax_credit_reported": 1000,
                "private_pension_income": income,
            }
            home = {"rent": 6000, "council_tax": 1500}
            home |= {"tenure_type": "RENT_PRIVATELY"}
            unit = {"would_claim_pc": True, "would_claim_uc": False}
            put = lambda d: {k: {year: v} for k, v in d.items()}
            sim = Simulation(
                situation={
                    "people": {"a": put(person)},
                    "benunits": {"b": {"members": ["a"], **put(unit)}},
                    "households": {"h": {"members": ["a"], **put(home)}},
                }
            )
            values = [round(float(sim.calculate(v, year).sum()), 2) for v in OUT]
            lines.append(f"EDGE {year} {income} {values}")
    pytest.fail("FAILED " + "\nFAILED ".join(lines))
