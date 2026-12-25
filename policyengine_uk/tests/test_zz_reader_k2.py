"""Throwaway: hashes of drawn homes, no new inputs."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import Simulation

REG = ["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
V = ["household_net_income", "household_benefits", "gov_spending", "hbai_household_net_income", "hbai_benefits", "household_tax",
     "universal_credit", "housing_benefit", "pip", "dla", "income_tax", "tax_free_childcare", "universal_childcare_entitlement",
     "targeted_childcare_entitlement", "extended_childcare_entitlement", "extended_childcare_entitlement_per_child",
     "extended_childcare_entitlement_total_per_child", "pre_budget_change_household_net_income"]

def draw(year, rng, n=50):
    P, B, H = {}, {}, {}
    for h in range(n):
        mem = []
        for b in range(1 + int(rng.random() < 0.3)):
            bm = []
            for a in range(1 + int(rng.random() < 0.6)):
                k = f"h{h}b{b}a{a}"
                inc = float(rng.choice([0, 1000, 9000, 12000.5, 30000, 99999.99, 100000, 100001, 150000]))
                P[k] = {"age": int(rng.choice([18, 20, 22, 24, 30, 45, 66, 80])), "employment_income": inc, "is_parent": True,
                        "self_employment_income": float(rng.choice([0, 0, 0, 5000, -2000])),
                        "pip": float(rng.choice([0, 0, 0, 82.30 * 52, 3000])), "dla": float(rng.choice([0, 0, 0, 1500])),
                        "savings_interest_income": float(rng.choice([0, 100])),
                        "uc_limited_capability_for_WRA": bool(rng.random() < 0.15)}
                bm.append(k)
            for c in range(int(rng.integers(0, 4))):
                k = f"h{h}b{b}c{c}"
                age = int(rng.integers(0, 7))
                P[k] = {"age": age, "date_of_birth": (year - age) * 10000 + int(rng.integers(1, 13)) * 100 + int(rng.integers(1, 29)),
                        "is_looked_after_by_local_authority": bool(rng.random() < 0.3)}
                bm.append(k)
            B[f"h{h}b{b}"] = {"members": bm}
            mem += bm
        H[f"h{h}"] = {"members": mem, "region": str(rng.choice(REG)), "rent": float(rng.choice([0, 6000, 12000])), "council_tax": 1500.0}
    t = lambda d: {k: {f: (v if f == "members" else {year: v}) for f, v in x.items()} for k, x in d.items()}
    return {"people": t(P), "benunits": t(B), "households": t(H)}

REFORMS = {"base": None, "pip+limit": {"gov.dwp.pip.daily_living.standard": {"2015-01-01.2035-12-31": 100},
           "gov.dfe.extended_childcare_entitlement.income.limit": {"2015-01-01.2035-12-31": 60000}}}

@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_table(part):
    out = []
    for year in list(range(2015, 2029))[part::4]:
        for nm, ref in REFORMS.items():
            sim = Simulation(situation=draw(year, np.random.default_rng(year * 7 + 1)), reform=ref)
            h = hashlib.sha256(); tot = []
            for v in V:
                x = np.asarray(sim.calculate(v, year)); h.update(x.tobytes()); tot.append(float(x.sum()))
            out.append(f"HASH {year} {nm} {h.hexdigest()[:16]} net={tot[0]:.2f} ext={tot[14]:.2f} uni={tot[12]:.2f} n={len(x)}")
    pytest.fail("\n" + "\n".join(out))
