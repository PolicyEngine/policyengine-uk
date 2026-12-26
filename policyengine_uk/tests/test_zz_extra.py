"""Throwaway: marginal rates and reforms on homes with an award for some months."""
import time
import numpy as np
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_homes import homes, situation


def test_extra():
    out = []
    drawn = [h for h in homes(60, 41) if not any("universal_credit" in u for u in h[1].values())]
    t = time.time()
    sim = Simulation(situation=situation(drawn))
    rate = np.asarray(sim.calculate("marginal_tax_rate", 2021))
    out.append(f"mtr {np.nanmin(rate):.3f} {np.nanmax(rate):.3f} nan {np.isnan(rate).sum()} {time.time()-t:.0f}s")
    for reform in ({"gov.dwp.universal_credit.elements.child.amount": {"2021": 300}},
                   {"gov.social_security_scotland.scottish_child_payment.amount": {"2021": 20}},
                   {"gov.dwp.universal_credit.means_test.reduction_rate": {"2021": 0.5}}):
        t = time.time()
        s = Simulation(situation=situation(drawn), reform=reform)
        n = np.asarray(s.calculate("household_net_income", 2021)); b = np.asarray(sim.calculate("household_net_income", 2021))
        base = np.asarray(s.baseline.calculate("household_net_income", 2021)) if getattr(s, "baseline", None) is not None else b
        out.append(f"{list(reform)[0][-30:]} change {(n-b).sum():.2f} min {(n-b).min():.2f} base same {np.abs(base-b).max():.4f} {time.time()-t:.0f}s")
    many = [h for h in homes(3000, 42) if not any("universal_credit" in u for u in h[1].values())]
    t = time.time(); s = Simulation(situation=situation(many)); t1 = time.time(); s.calculate("household_net_income", 2021); a = time.time() - t1
    s = Simulation(situation=situation(many, 2020), ); t1 = time.time(); s.calculate("household_net_income", 2020); out.append(f"3000 homes 2021 {a:.1f}s 2020 {time.time()-t1:.1f}s")
    raise AssertionError("\n".join(out))
