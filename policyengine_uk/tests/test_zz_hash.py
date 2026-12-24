import hashlib
import random

import numpy as np

from policyengine_uk import Simulation

PERSON = [
    "employment_income", "statutory_sick_pay", "private_pension_income",
    "savings_interest_income", "dividend_income", "self_employment_income",
    "property_income", "state_pension_reported", "employee_pension_contributions_reported",
    "miscellaneous_income", "cash_isa_balance", "lifetime_isa_balance",
    "stocks_and_shares_isa_balance", "jsa_contrib_reported",
]
HOME = [
    "savings", "directly_held_shares", "unit_and_investment_trusts", "corporate_wealth",
    "owned_land", "other_residential_property_value", "other_residential_property_secured_debt",
]


def test_print():
    lines = []
    for seed in range(4):
        rng = np.random.default_rng(seed)
        n = 1500
        people, units, homes = {}, {}, {}
        for i in range(n):
            names = [f"p{i}_{j}" for j in range(1 + i % 3)]
            for name in names:
                people[name] = {"age": {2026: int(rng.integers(18, 90))}}
                for v in PERSON:
                    if rng.random() < 0.4:
                        people[name][v] = {2026: float(np.round(rng.lognormal(8.5, 1.2), 2))}
            units[f"b{i}"] = {"members": names}
            homes[f"h{i}"] = {
                "members": names, "region": {2026: "LONDON"},
                "tenure_type": {2026: "OWNED_OUTRIGHT"},
                "main_residence_value": {2026: 3_000_000},
            }
            for v in HOME:
                if rng.random() < 0.4:
                    homes[f"h{i}"][v] = {2026: float(np.round(rng.lognormal(8, 1.5), 2))}
        sim = Simulation(situation={"people": people, "benunits": units, "households": homes})
        for year in range(2028, 2032):
            e = np.asarray(sim.calculate("high_value_council_tax_surcharge_deferral_eligible", year))
            d = np.asarray(sim.calculate("high_value_council_tax_surcharge_deferred", year))
            s = np.asarray(sim.calculate("high_value_council_tax_surcharge", year))
            h = hashlib.sha256(e.tobytes() + d.tobytes() + s.tobytes()).hexdigest()[:16]
            lines.append(f"HASH {seed} {year} {int(e.sum())} of {n} {d.sum():.2f} {h}")
    raise AssertionError("\n".join(lines))
