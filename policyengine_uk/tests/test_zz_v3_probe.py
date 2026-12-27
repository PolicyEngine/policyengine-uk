"""Throwaway: one drawn person with a wrong tax entered."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_v3_sums import PAY, build, law


def test_probe():
    p = dict(employment_income=8_284.44, employee_pension_contributions=8_284.44, dividend_income=19_214.16, state_pension=10_380.34, age=73)
    homes = [("N", [[p]])]
    out = []
    for tax in (None, 3_788.21):
        sim = build(2029, homes, {"income_tax_pre_charges": [tax]} if tax else None)
        v = lambda n: round(float(sim.calculate(n, 2029).sum()), 2)
        want, _, _ = law(sim, 2029, homes)
        out.append(f"tax {tax}: paid {v(PAY)} law on this household's own benefits {want[0]:.2f} pension credit {v('pension_credit')} winter fuel {v('winter_fuel_payment')} charge {v('winter_fuel_payment_charge')} Step 5 {v('income_tax_pre_charges')}")
    pytest.fail("PROBE " + "\n".join(out), pytrace=False)
