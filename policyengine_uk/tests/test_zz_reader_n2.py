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
def movers(y):
    hs = Z.draw(y, 66); v = [x for x in Z.ALL if x != "winter_fuel_payment"]
    a, b = (Z.work(s, f"x{y}", [dict(name="x", year=y, homes=hs, vars=v)])["jobs"][0]["v"] for s in ("head", "main")); o = []
    hid, bid, slot, facts, mar = Z.index(hs); d = a["household_net_income"] - b["household_net_income"]
    for h in np.where(d > .02)[0]: o.append((0, y, int(h), "NET INCOME UP %.2f" % d[h]))
    bh = np.zeros(bid.max() + 1, int); bh[bid] = hid
    for k, s in (("universal_credit", -1), ("housing_benefit", 1), ("council_tax_benefit", 1), ("pension_credit", 1), ("universal_credit", 1)):
        x = a[k] - b[k]; x = np.bincount(bh, x, len(hs)) if len(x) != len(hs) else x
        w = np.where(s * x > .02)[0]
        for h in w[:1]: o.append((1, y, int(h), f"{k} {x[h]:+.2f}, net income {d[h]:+.2f}"))
    return o
def test_more():
    Z.setup(); t0 = time.time(); L = []
    with ThreadPoolExecutor(4) as ex:
        M = [x for r in ex.map(movers, [2016, 2019, 2022, 2024, 2026, 2028, 2029, 2030, 2015, 2017, 2018, 2020, 2021, 2023, 2025, 2027]) for x in r]
    seen = {}
    pick = []
    for x in sorted(M):
        k = x[3].split(" ")[0] + ("-" if " -" in x[3].split(",")[0] else "+")
        if seen.get(k, 0) < 2: seen[k] = seen.get(k, 0) + 1; pick.append(x)
    for _, y, h, s in pick:
        ho = Z.draw(y, 66)[h]; L.append(f"## {s} | {y} home {h} {ho['facts']['region']} rent {ho['facts']['rent']} ct {ho['facts']['council_tax']}")
        for bu in ho["bus"]: L.append(("     married " if bu["facts"]["is_married"] else "     ") + str([{k: v for k, v in f.items() if v and k != "would_claim_marriage_allowance"} for f in bu["people"]])[:380])
    D = "2015-01-01.2035-12-31"
    Z.REF = {k: {D: v} for k, v in {"gov.hmrc.income_tax.rates.uk[0].rate": .25, "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10000, "gov.hmrc.cgt.basic_rate": .28, "gov.hmrc.cgt.higher_rate": .34, "gov.hmrc.cgt.additional_rate": .34}.items()}
    Z.AF = 1 / 3; Z.N = 24; Z.YEARS = [2019, 2024, 2026, 2030]; Z.setup = lambda: None
    try: Z.test_compare()
    except BaseException as e: L.append("REFORM"); L += [x for x in str(e).split("\n") if " size " not in x][:30]
    L.append(f"{time.time()-t0:.0f}s"); pytest.fail("\n".join(x[:395] for x in L[-86:]), pytrace=False)
