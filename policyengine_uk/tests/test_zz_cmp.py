"""Throwaway: digests of made-up homes with no housing costs entered, for each year."""
import hashlib
import numpy as np
import pytest
from policyengine_uk.tests.test_listing_order import REGIONS, households, simulate

NAMES = (
    "additional_minimum_guarantee minimum_guarantee guarantee_credit savings_credit "
    "pension_credit housing_benefit housing_benefit_non_dep_deductions "
    "household_benefits_individual_non_dep_deduction council_tax_reduction universal_credit "
    "income_support esa_income jsa_income child_tax_credit working_tax_credit child_benefit "
    "winter_fuel_payment income_tax household_benefits household_tax household_net_income gov_balance"
).split()


@pytest.mark.parametrize("start", range(2015, 2031, 4))
def test_digest(start):
    raise AssertionError("\n".join(one(year) for year in range(start, start + 4)))


def one(year):
    tables = households(year * 7 + 1, 540, False)
    sim = simulate(tables, year)
    out = []
    for name in NAMES:
        try:
            v = np.asarray(sim.calculate(name, year))
        except Exception as e:
            out.append(f"{name}={type(e).__name__}")
            continue
        out.append(f"{name}={hashlib.sha256(np.round(v.astype(float), 2).astype(np.float64).tobytes()).hexdigest()[:8]}:{(v != 0).sum()}")
    whole = hashlib.sha256(" ".join(o.split(":")[0] for o in out).encode()).hexdigest()[:12]
    pc = np.asarray(sim.calculate("pension_credit", year))
    return (f"DIGEST {year} {whole} homes 540 regions {len(REGIONS)} PC>0 {(pc > 0).sum()} HB>0 {(np.asarray(sim.calculate('housing_benefit', year)) > 0).sum()} total {float(pc.astype(float).sum()):.2f}")
