"""Throwaway: the deepest nesting of each yearly value, asked for first in a fresh simulation."""
import sys, time, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_deep_q3 import CUT, RATE, Y, build

REFORM = 'rate'
NAMES = """
gov_balance
tv_licence
income_decile
pension_credit_earnings_disregard
gov_tax
gov_spending
household_net_income
hbai_household_net_income
equiv_hbai_household_net_income
household_income_decile
in_poverty
in_poverty_ahc
in_deep_poverty
household_benefits
household_tax
universal_credit
universal_credit_pre_benefit_cap
pension_credit
housing_benefit
council_tax_benefit
income_tax
gift_aid_charge
capital_gains_tax
makes_marriage_allowance_election
uses_property_allowance
benefit_cap_reduction
working_tax_credit
child_tax_credit
esa_income
income_support
winter_fuel_payment
winter_fuel_payment_charge
winter_fuel_payment_charge_ceiling
legacy_means_test_deducted_income_tax
warm_home_discount
hbai_benefits
housing_benefit_pre_benefit_cap
uc_income_tax_on_earnings
pension_credit_income
has_uc_award_with_carer_element""".split()


@pytest.mark.parametrize("shard", range(4))
def test_peak(shard, monkeypatch):
    here, f = 0, sys._getframe()
    while f: here += 1; f = f.f_back
    peak = [0]
    original = Simulation.calculate
    frame = sys._getframe

    def spy(self, name, *a, **k):
        # frame(n) fails unless more than n calls are nested.
        try:
            while True:
                frame(peak[0])
                peak[0] += 1
        except ValueError:
            pass
        return original(self, name, *a, **k)

    sys.setrecursionlimit(4000)
    t0 = time.time()
    fresh = build(dict(cut=CUT, rate=RATE)[REFORM])
    made = time.time() - t0
    monkeypatch.setattr(Simulation, "calculate", spy)
    out, copies = [], 0.0
    for name in NAMES[shard::4]:
        if time.time() - t0 > 1000: break
        t = time.time(); sim = fresh.clone(); copies += time.time() - t
        peak[0] = 0
        try:
            v = np.asarray(sim.calculate(name, Y))
            v = np.round(v.astype(float), 2) + 0.0 if v.dtype.kind in "fiub" else v
            code = f"{zlib.crc32(' '.join(map(str, v.tolist())).encode()) & 0xffff:04x}"
        except Exception as e:
            code = type(e).__name__
        out.append(f"{peak[0] - here}:{code}")
        del sim
    n = len(NAMES[shard::4])
    text = " ".join(out)
    pytest.fail("\n".join([f"PEAK|{shard}|{len(out)}/{n}|build {made:.0f}s|copies {copies:.0f}s|{time.time() - t0:.0f}s"] + [f"Q|{shard}|{text[i:i + 370]}" for i in range(0, len(text), 370)]), pytrace=False)
