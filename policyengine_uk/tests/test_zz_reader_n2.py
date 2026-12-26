"""Throwaway comparison, not for merging."""
import importlib.util, time, re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
sp = importlib.util.spec_from_file_location("zz_lib_n2", Path(__file__).with_name("zz_lib_n2.py")); Z = importlib.util.module_from_spec(sp); sp.loader.exec_module(Z)
np.set_printoptions(linewidth=300, suppress=True, precision=2)
def detail(a):
    y, h, unit = a; al = Z.draw(y, 66); h = int(Z.index(al)[0][Z.index(al)[1] == h][0]) if unit else h; hs = [al[h]]; L = [f"## {y} home {h} {hs[0]['facts']}"]
    vs = Z.PV + ["universal_credit", "pension_credit", "council_tax_benefit", "legacy_means_test_deducted_income_tax", "income_tax_reductions", "income_tax_charges", "household_net_income", "dividend_income_tax", "savings_income_tax", "earned_income_tax", "property_income_tax"]
    hd = Z.work("head", f"d{y}{h}", [dict(name="h", year=y, homes=hs, vars=vs)])["jobs"][0]["v"]
    hid, bid, slot, facts, mar = Z.index(hs); J = [dict(name="main", year=y, homes=hs, vars=vs), dict(name="as_head", year=y, homes=hs, vars=vs, force={"makes_marriage_allowance_election": hd["makes_marriage_allowance_election"] > 0, "uses_property_allowance": hd["uses_property_allowance"] > 0})]
    for e in range(3): J.append(dict(name=f"elect{e}", year=y, homes=hs, vars=vs, force={"makes_marriage_allowance_election": mar & (slot == e - 1), "uses_property_allowance": hd["uses_property_allowance"] > 0}))
    R = [("head", hd)] + [(j["name"], j["v"]) for j in Z.work("main", f"d{y}{h}", J)["jobs"]]
    L.append(str([{k: v for k, v in f.items() if v and k != "would_claim_marriage_allowance"} for f in facts])[:390])
    keep = [v for v in vs if v in hd and any(v in r and np.any(r[v] != hd[v]) for _, r in R)]
    for n, r in R: L.append(f"  {n}: " + " ".join(f"{v[:26]}={np.round(r[v],2).tolist()}" for v in ["income_tax"] + keep if v in r and v != "allowances")[:385])
    return L
def ext(y):
    hs = Z.draw(y, 66); v = [x for x in Z.ALL if x != "winter_fuel_payment"]
    a, b = (Z.work(s, f"x{y}", [dict(name="x", year=y, homes=hs, vars=v)])["jobs"][0]["v"] for s in ("head", "main")); return y, a, b
def test_more():
    Z.setup(); t0 = time.time(); L = []
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(detail, [(2028, 23, 1), (2029, 30, 1), (2029, 58, 1), (2025, 56, 0)]): L += r
        E = {}
        for y, a, b in ex.map(ext, range(2015, 2031)):
            for k in a:
                if k in b: d = a[k] - b[k]; c = E.setdefault(k, [0, 0, 0, 0]); c[0] = max(c[0], d.max()); c[1] = min(c[1], d.min()); c[2] += int((d > .005).sum()); c[3] += int((d < -.005).sum())
    L.append("head less main, 16 years: " + "")
    L += [f"   {k}: up to +{v[0]:.2f} ({v[2]}), {v[1]:.2f} ({v[3]})" for k, v in E.items() if v[2] or v[3]]
    # reform: basic rate 25%, allowance 10,000, higher CGT rates; everyone's response at the default elasticity
    Z.REF = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2015-04-06": .25}, "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2015-04-06": 10000}, "gov.hmrc.cgt.basic_rate": {"2015-04-06": .28}, "gov.hmrc.cgt.higher_rate": {"2015-04-06": .34}, "gov.hmrc.cgt.additional_rate": {"2015-04-06": .34}}
    Z.AF = 1 / 3; Z.N = 24; Z.YEARS = [2018, 2026, 2029]; Z.setup = lambda: None
    try: Z.test_compare()
    except BaseException as e: L.append("REFORM"); L += [x for x in str(e).split("\n") if " size " not in x][:25]
    L.append(f"{time.time()-t0:.0f}s"); pytest.fail("\n".join(x[:395] for x in L[-86:]), pytrace=False)
