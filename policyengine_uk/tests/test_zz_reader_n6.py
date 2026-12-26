"""Throwaway comparison, not for merging."""
import importlib.util, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
sp = importlib.util.spec_from_file_location("zz_lib_n2", Path(__file__).with_name("zz_lib_n2.py")); Z = importlib.util.module_from_spec(sp); sp.loader.exec_module(Z)
BR = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 0.25}}
PA = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026": 10000}}
CG = {"gov.hmrc.cgt.basic_rate": {"2026": 0.28}, "gov.hmrc.cgt.higher_rate": {"2026": 0.34}, "gov.hmrc.cgt.additional_rate": {"2026": 0.34}}
LS = {"gov.simulation.labour_supply_responses.substitution_elasticity": {"2026": 0.25}, "gov.simulation.labour_supply_responses.income_elasticity": {"2026": -0.05}}
def home(region, *bus, **f): return {"bus": [{"people": [dict(p) for p in ppl], "facts": {"is_married": m}} for m, ppl in bus], "facts": {"region": region, **f}}
H1 = home("SCOTLAND", (True, [dict(age=50, property_income=300.54, property_rental_income=300.54, property_finance_costs=3566.44, gift_aid=21.31), dict(age=51)]), (False, [dict(age=24, employment_income=50270, capital_gains_before_response=25068.29)]))
H2 = home("LONDON", (True, [dict(age=71, property_income=898.79, property_rental_income=898.79, property_finance_costs=646.94, gift_aid=900), dict(age=70, personal_pension_contributions=391.87, gift_aid=600)]))
H3 = home("WALES", (True, [dict(age=40, employment_income=13830, capital_gains_before_response=9000, gift_aid=1500), dict(age=41, employment_income=12569, gift_aid=400, capital_gains_before_response=4000)]), (False, [dict(age=30, employment_income=12000, gift_aid=700, capital_gains_before_response=5000)]))
V = ["income_tax", "gift_aid_charge", "capital_gains_tax", "capital_gains", "makes_marriage_allowance_election", "uses_property_allowance", "household_net_income", "universal_credit", "employment_income"]
def pair(a):
    name, homes, ref, vs = a; o = []
    for side in ("head", "main"):
        w = Z.work(side, name, [dict(name=name, year=2026, homes=homes, vars=vs, reform=ref)], 420); o.append(w["jobs"][0] if w["jobs"] else {"t": -1, "error": w["err"]})
    return name, o
one = lambda region, y, **f: (home(region, (False, [dict(dict(age=45), **f)])), y)

def test_cases():
    Z.setup(); t0 = time.time(); L = []
    allr = {**BR, **PA, **CG}
    R = [("P0 homes basic rate IT", [H1, H2], BR, ["income_tax"]), ("P0 homes 3 reforms IT", [H1, H2, H3], allr, ["income_tax"]), ("P0 homes 3 reforms HNI", [H1, H2, H3], allr, ["household_net_income"]),
         ("home3 3 reforms", [H3], allr, V), ("home1 CGT only", [H1], CG, ["income_tax"]), ("home3 LSR+3", [H3], {**allr, **LS}, V), ("P0 homes none", [H1, H2, H3], None, V), ("home2 PA only", [H2], PA, ["income_tax"])]
    with ThreadPoolExecutor(2) as ex:
        for name, o in ex.map(pair, R):
            h, m = o; L.append(f"{name}: head {h['t']:.0f}s main {m['t']:.0f}s ratio {h['t']/max(m['t'],.1):.2f} {h.get('error','')[:200]} {m.get('error','')[:120]}")
            for v in V:
                a, b = h.get("v", {}).get(v), m.get("v", {}).get(v)
                if a is not None and b is not None and (v in ("income_tax", "gift_aid_charge") or np.abs(a - b).max() > 0): L.append(f"   {v}: head {np.round(a,2).tolist()} main {np.round(b,2).tolist()}")
                elif a is not None and v == "gift_aid_charge": L.append(f"   charge {np.round(a,2).tolist()}")
    # hand cases by year
    kid = dict(age=6); uc = dict(would_claim_uc=True)
    lp = lambda **f: {"bus": [{"people": [dict(dict(age=40), **f), kid], "facts": {"is_married": False, "would_claim_uc": True}}], "facts": {"region": "LONDON"}}
    C = [("wages 12570 g1000", one("LONDON", 2026, employment_income=12570, gift_aid=1000)), ("wages 13570", one("LONDON", 2026, employment_income=13570, gift_aid=1000)), ("wages 30000", one("LONDON", 2026, employment_income=30000, gift_aid=1000)),
         ("neg gift 55000", one("LONDON", 2026, employment_income=55000, gift_aid=-1000)), ("55000 no gift", one("LONDON", 2026, employment_income=55000)),
         ("EIS 1200 20000 married", (home("LONDON", (True, [dict(age=45, employment_income=20000, gift_aid=1000, other_tax_credits=1200), dict(age=45)])), 2026)),
         ("CGT 13000 2024", one("WALES", 2024, capital_gains=13000, gift_aid=7200)), ("CGT same, 1000 paid", one("WALES", 2024, capital_gains=13000, gift_aid=7200, capital_gains_tax=1000)), ("CGT same, 1800 paid", one("WALES", 2024, capital_gains=13000, gift_aid=7200, capital_gains_tax=1800)),
         ("2015 45000 div +20000", one("LONDON", 2015, employment_income=20000, dividend_income=50000)), ("LP emp 12570 no gift", (lp(employment_income=12570), 2026))]
    C += [(f"LP emp 12570 g{g}", (lp(employment_income=12570, gift_aid=g), 2026)) for g in (1000,)] + [(f"LP emp 12570 g{g} paid {p}", (lp(employment_income=12570, gift_aid=g, employment_income_tax_paid=p), 2026)) for g, p in ((1000, 250), (3000, 750), (10056, 2514))]
    C += [("LP TRADE 12570 no gift", (lp(self_employment_income=12570), 2026)), ("LP TRADE 12570 g1000", (lp(self_employment_income=12570, gift_aid=1000), 2026)), ("LP TRADE + uc_tax_on_trade 250", (lp(self_employment_income=12570, gift_aid=1000, uc_income_tax_on_trade=250), 2026)), ("LP TRADE + uc_tax_on_earnings 250", (lp(self_employment_income=12570, gift_aid=1000, uc_income_tax_on_earnings=250), 2026)), ("LP TRADE + employment_income_tax_paid 250", (lp(self_employment_income=12570, gift_aid=1000, employment_income_tax_paid=250), 2026)),
          ("LP TRADE 13820 no gift (tax 250)", (lp(self_employment_income=13820), 2026)),
          ("UC couple: pension 12570 g1000, partner wage 20000, child", ({"bus": [{"people": [dict(age=60, private_pension_income=12570, gift_aid=1000), dict(age=45, employment_income=20000), kid], "facts": {"is_married": True, "would_claim_uc": True}}], "facts": {"region": "LONDON", "rent": 9000, "tenure_type": "RENT_PRIVATELY"}}, 2026))]
    vs = ["income_tax", "gift_aid_charge", "capital_gains_tax", "universal_credit", "uc_income_tax_on_trade", "uc_income_tax_on_earnings", "makes_marriage_allowance_election", "household_net_income", "national_insurance"]
    names = [n for n, _ in C]; jobs = [dict(name=n, year=y, homes=[h], vars=vs) for n, (h, y) in C]
    rng = np.random.default_rng(1); D = []
    for i in range(300):
        w = 10600 + round(float(rng.uniform(0, rng.choice([5000, 30000, 100000]))), 2); d = round(float(rng.uniform(0, rng.choice([4000, 20000, 90000]))), 2); D.append((min(w, 95000 - min(d, 60000)) if w + d > 95000 else w, d, float(rng.choice([0, .01, 500, round(d * .4, 2), round(float(rng.uniform(0, 40000)), 2)]))))
    D = [(max(10600., w), d, g) for w, d, g in D if max(10600., w) + d <= 100000]
    jobs.append(dict(name="div", year=2015, homes=[one("LONDON", 0, employment_income=w, dividend_income=d, gift_aid=g)[0] for w, d, g in D], vars=vs))
    with ThreadPoolExecutor(2) as ex: h, m = ex.map(lambda s: Z.work(s, "hand", jobs, 420), ("head", "main"))
    for i, nm in enumerate(names):
        a, b = h["jobs"][i], m["jobs"][i]
        if "v" not in a or "v" not in b: L.append(nm + str(a.get("error"))[:300]); continue
        f = lambda r: " ".join(f"{k.replace('household_net_income','HNI').replace('universal_credit','UC')}={np.round(x,2).tolist()}" for k, x in r["v"].items() if np.any(x) or k == "income_tax")
        L.append(f"{nm}: HEAD {f(a)}"[:390]); L.append(f"     main {f(b)}"[:390])
    a, b = h["jobs"][-1], m["jobs"][-1]
    if "v" in a and "v" in b:
        worse = [0, 0]; mx = [0., 0.]; below = above = 0; ex_ = ""
        for i, (w, d, g) in enumerate(D):
            t, G = w - 10600, 1.25 * g; bl = 31785 + G; hl = 150000 + G
            f1 = lambda x: .2 * min(x, bl) + .4 * max(0, min(x, hl) - bl) + .45 * max(0, x - hl)
            f2 = lambda x: .1 * min(x, bl) + .325 * max(0, min(x, hl) - bl) + .375 * max(0, x - hl)
            liab = f1(t) + f2(t + d) - f2(t); law = max(liab, .25 * g) - .1 * d; ni = a["v"]["national_insurance"][i]
            net = w + .9 * d - law - ni; r = []
            for k, x in enumerate((a, b)): r += [abs(x["v"]["income_tax"][i] - law), abs(x["v"]["household_net_income"][i] - net)]
            for k in (0, 1):
                if r[k] > r[k + 2] + .02: worse[k] += 1; mx[k] = max(mx[k], r[k] - r[k + 2]); ex_ = f"{w},{d},{g} law {law:.2f} head {a['v']['income_tax'][i]:.2f} main {b['v']['income_tax'][i]:.2f} net {net:.2f} {a['v']['household_net_income'][i]:.2f} {b['v']['household_net_income'][i]:.2f}"
            q = a["v"]["income_tax"][i] - law; above += q > .02; below += q < -.02
        nd = [i for i, x in enumerate(D) if x[2] == 0]; same = all((a["v"][v][nd] == b["v"][v][nd]).all() for v in vs if v in b["v"])
        L.append(f"2015-16 {len(D)} drawn, dividends: further from law than main: Income Tax {worse[0]} (max {mx[0]:.2f}), net income {worse[1]} (max {mx[1]:.2f}); head above law {above}, below {below}; charge>0 {int((a['v']['gift_aid_charge']>0).sum())}; no-gift identical {same}; e.g. {ex_}")
    else: L.append("div " + str(a.get("error"))[:300] + str(b.get("error"))[:300])
    L.append(f"{time.time()-t0:.0f}s"); pytest.fail("\n".join(x[:395] for x in L[-86:]), pytrace=False)
