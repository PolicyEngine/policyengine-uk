"""Throwaway check: made-up couples under current law, one hash for each year and output."""

import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

OUT = [
    "income_tax",
    "makes_marriage_allowance_election",
    "uses_property_allowance",
    "marriage_allowance",
    "winter_fuel_payment_charge",
    "pension_credit",
    "housing_benefit",
    "council_tax_reduction",
    "household_net_income",
]


@pytest.mark.parametrize("reform", [None, "allowance"])
@pytest.mark.parametrize("year", [2016, 2021, 2025, 2026, 2029])
def test_law(year, reform):
    rng = np.random.default_rng(year)
    people, benunits, homes = {}, {}, {}
    for i in range(400):
        names = [f"a{i}", f"b{i}"]
        for n in names:
            rent = float(rng.choice([0, 0, 800, 2_000, 9_000]))
            values = {
                "age": int(rng.choice([35, 50, 68, 75, 82])),
                "employment_income": float(rng.choice([0, 0, 4_000, 12_000, 31_000])),
                "self_employment_income": float(rng.choice([0, 0, 0, 7_000])),
                "private_pension_income": float(rng.choice([0, 3_000, 12_900, 36_000])),
                "state_pension_reported": float(rng.choice([0, 0, 9_000])),
                "savings_interest_income": float(rng.choice([0, 0, 1_500, 6_000])),
                "dividend_income": float(rng.choice([0, 0, 900, 4_000])),
                "gift_aid": float(rng.choice([0, 0, 0, 400])),
                "property_rental_income": rent,
                "property_income": rent * 0.8,
                "property_finance_costs": rent * float(rng.choice([0, 0.05, 0.4])),
            }
            people[n] = {k: {year: v} for k, v in values.items()}
        benunits[f"u{i}"] = {"members": names, "is_married": {year: bool(i % 5)}}
        homes[f"h{i}"] = {
            "members": names,
            "region": {year: ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][i % 4]},
        }
    change = {
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {f"{year}": 9_000}
    }
    s = Simulation(
        situation={"people": people, "benunits": benunits, "households": homes},
        reform=change if reform else None,
    )
    rows = []
    for v in OUT:
        x = np.asarray(s.calculate(v, year))
        rows.append(f"{v[:9]}={hashlib.sha256(x.tobytes()).hexdigest()[:8]}/{x.sum():.0f}")
    pytest.fail(f"E   LAW {year} {reform}: " + " ".join(rows), pytrace=False)
