"""Throwaway comparison, not for merging."""
import importlib.util, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
sp = importlib.util.spec_from_file_location("zz_lib_n2", Path(__file__).with_name("zz_lib_n2.py")); Z = importlib.util.module_from_spec(sp); sp.loader.exec_module(Z)
VS = ["income_tax", "gift_aid_charge", "pension_credit", "housing_benefit", "council_tax_benefit", "universal_credit", "legacy_means_test_deducted_income_tax", "uc_income_tax_on_trade", "makes_marriage_allowance_election", "household_net_income"]
def H(ppl, married=False, region="LONDON", bu={}, **f): return {"bus": [{"people": ppl, "facts": {"is_married": married, **bu}}], "facts": {"region": region, **f}}
D = "legacy_means_test_deducted_income_tax"
C = []
def pens(nm, y, region, g, tax, others=(), married=False, rent=0, ct=0, **f):
    base = dict(age=72, **f); hh = {k: v for k, v in dict(rent=rent, council_tax=ct).items() if v}
    if rent: hh["tenure_type"] = "RENT_FROM_COUNCIL"
    bu = {"would_claim_housing_benefit": True}
    C.append((f"{nm} {y} {region} g{g}", y, [H([dict(base, gift_aid=x, **e), *others], married, region, bu, **hh) for x, e in ((0, {}), (g, {}), (g, {D: tax}))]))
for reg in ("LONDON", "SCOTLAND"):
    pens("single SP 11000", 2026, reg, 100, 25, state_pension=11000)
pens("single SP 11000", 2026, "WALES", 1000, 250, state_pension=11000)
pens("single SP 11000", 2026, "LONDON", 20, 5, state_pension=11000)
pens("single SP 7000 + PP 5000 rent CT", 2026, "LONDON", 1000, 250, state_pension=7000, private_pension_income=5000, rent=7000, ct=1500)
pens("single SP 9000 + PP 3500 rent, over PC", 2026, "NORTH_WEST", 1000, 250, state_pension=9000, private_pension_income=3560, rent=6000, ct=1500)
pens("couple 9000+5000", 2026, "LONDON", 400, 100, others=(dict(age=71, state_pension=5000),), married=True, state_pension=9000)
pens("single SP 6000", 2016, "LONDON", 200, 50, state_pension=6000)
pens("single SP 8000", 2020, "NORTHERN_IRELAND", 200, 50, state_pension=8000)
kid = dict(age=1); ub = {"would_claim_uc": True}
def trade(nm, y, region, g, tax, kids=1, **f):
    C.append((f"{nm} {y} {region} g{g}", y, [H([dict(age=40, gift_aid=x, **e, **f), *[kid] * kids], False, region, ub) for x, e in ((0, {}), (g, {}), (g, dict(uc_income_tax_on_trade=tax, uc_income_tax_on_earnings=tax)))]))
trade("trader 12570", 2026, "LONDON", 1000, 250, self_employment_income=12570)
trade("trader 12570", 2026, "SCOTLAND", 100, 25, self_employment_income=12570)
trade("trader 12000", 2020, "WALES", 400, 100, self_employment_income=12000)
trade("trader no child 9000", 2026, "NORTH_WEST", 200, 50, kids=0, self_employment_income=9000)
def job(side):
    w = Z.work(side, "ben", [dict(name=n, year=y, homes=[x], vars=VS) for n, y, h in C for x in h], 900); J = w["jobs"]; o = []
    for i, (n, y, h) in enumerate(C):
        v = {}
        for k in VS:
            r = [J[3 * i + j].get("v", {}).get(k, np.zeros(1)) for j in range(3)]; v[k] = np.concatenate(r)
        o.append({"name": n, "v": v})
    return {"jobs": o}
def test_benefits():
    Z.setup(); L = []
    with ThreadPoolExecutor(2) as ex: h, m = ex.map(job, ("head", "main"))
    for a, b in zip(h["jobs"], m["jobs"]):
        if "v" not in a or "v" not in b or "error" in a: L.append(a["name"] + str(a.get("error"))[:300]); continue
        hh = lambda r, v: np.round(r["v"][v], 2).tolist()
        k = [v for v in VS if np.any(a["v"][v]) or np.any(b["v"][v])]
        L.append(f"{a['name']}: [no gift, gift, gift with tax entered] HEAD " + " ".join(f"{v[:22]}={hh(a, v)}" for v in k)); L.append("    main " + " ".join(f"{v[:22]}={hh(b, v)}" for v in k if v not in ("gift_aid_charge",)))
        n = a["v"]["household_net_income"]; q = b["v"]["household_net_income"]; law = n[2]
        L.append(f"    net income change from the gift: law {law-n[0]:.2f}; head {n[1]-n[0]:.2f}; main {q[1]-q[0]:.2f}; off: head {abs(n[1]-law):.2f} main {abs(q[1]-law):.2f}" + ("  HEAD FURTHER" if abs(n[1]-law) > abs(q[1]-law) + .02 else ""))
    pytest.fail("\n".join(x[:395] for x in L[-60:]), pytrace=False)
