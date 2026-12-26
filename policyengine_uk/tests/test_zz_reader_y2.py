import warnings
from decimal import Decimal as D, ROUND_CEILING
import numpy as np, pandas as pd, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.tests.test_zz_reader_y import Core, SMP, SPP, MA, R, OUT, show

def fm(awe, w1=None, w2=None, qy=None, emp=True, **x):
    d = {"age": 32, SMP + "_average_weekly_earnings": awe, SMP + "_continuous_employment": emp}
    if w1 is not None: d[SMP + "_earnings_related_weeks"] = w1
    if w2 is not None: d[SMP + "_later_weeks"] = w2
    if qy is not None: d[SMP + "_qualifying_year"] = qy
    return {**d, **x}

def sim(people, year=2025, homes=None, **o):
    ps = {f"p{i}": {k: (v if isinstance(v, dict) else {year: v}) for k, v in d.items()} for i, d in enumerate(people)}
    homes = homes or [[i] for i in range(len(people))]
    return Simulation(situation=dict(people=ps, benunits={f"b{i}": {"members": [f"p{j}" for j in h]} for i, h in enumerate(homes)},
        households={f"h{i}": {"members": [f"p{j}" for j in h], "region": {year: "LONDON"}} for i, h in enumerate(homes)}), **o)
S = [SMP + "_received", "maternity_allowance", "household_net_income"]
M25 = {2025: 7300.02}

def table(cases):
    L = []
    for k, f in cases:
        try: L.append(f"{k}: {f()}")
        except Exception as e: L.append(f"{k}: {type(e).__name__} {str(e)[:230]}")
    pytest.fail("\n" + "\n".join(L), pytrace=False)

class NoSMP(Reform):
    def apply(self): self.neutralize_variable(SMP)

def test_allowance():
    one = lambda *a, y=(2025, 2026, 2027), **k: show(sim(list(a), **k), S, y)
    F = dict(w1={2026: 6}, w2={2026: 33})
    def later():
        s = sim([fm(500, **F, **{MA: M25})]); a = show(s, S, (2026,)); s.set_input(MA, 2026, np.array([971.6])); return a + " -> set_input 971.60: " + show(s, S, (2026,))
    table([
        ("A1 full SMP, MA25", lambda: one(fm(500, **F, **{MA: M25}))),
        ("A2 + MA26=971.60", lambda: one(fm(500, **F, **{MA: {2025: 7300.02, 2026: 971.6}}))),
        ("A3 + MA26=0", lambda: one(fm(500, **F, **{MA: {2025: 7300.02, 2026: 0}}))),
        ("A4 38 weeks", lambda: one(fm(500, {2026: 6}, {2026: 32}, **{MA: M25}))),
        ("A5 38 6/7 weeks", lambda: one(fm(500, {2026: 6}, {2026: 32 + 6 / 7}, **{MA: M25}))),
        ("A6 over-long 9+40", lambda: one(fm(500, {2026: 9}, {2026: 40}, **{MA: M25}))),
        ("A7 under the limit", lambda: one(fm(100, **F, **{MA: M25}))),
        ("A8 no employment", lambda: one(fm(500, emp=False, **F, **{MA: M25}))),
        ("A9 cash SMP26 same amount", lambda: one({"age": 32, SMP: {2026: 9112.56}, MA: M25})),
        ("A10 cash SMP26 + facts", lambda: one(fm(500, **F, **{MA: M25, SMP: {2026: 9112.56}}))),
        ("A11 two in home: full SMP + neighbour MA25", lambda: one(fm(500, **F, **{MA: M25}), {"age": 30, MA: M25}, homes=[[0, 1]])),
        ("A12 neighbour gives MA26=1000", lambda: one(fm(500, **F, **{MA: M25}), {"age": 30, MA: {2026: 1000}}, {"age": 30, MA: M25})),
        ("A13 SMP abolished", lambda: one(fm(500, **F, **{MA: M25}), reform=NoSMP)),
        ("A14 set later", later),
        ("A15 same-year MA and full SMP 2025", lambda: one(fm(500, 6, 33, **{MA: 7300.02}))),
        ("A16 full SMP25, MA26 due 1000", lambda: one(fm(500, 6, 33, **{MA: {2026: 1000}}))),
    ])

def test_april():
    one = lambda *a, y=(2025, 2026, 2027), **k: show(sim(list(a), **k), S[:1], y)
    L = []
    for awe in (124.99, 125, 126, 128.99, 129, 500):
        L += [(f"B {awe} 6+10|23", lambda a=awe: one(fm(a, {2025: 6}, {2025: 10, 2026: 23}))),
              (f"B {awe} 3|3+33", lambda a=awe: one(fm(a, {2025: 3, 2026: 3}, {2026: 33}))),
              (f"B {awe} paid 26 only, qy none/2025", lambda a=awe: one(fm(a, {2026: 6}, {2026: 33})) + " / " + one(fm(a, {2026: 6}, {2026: 33}, 2025))),
              (f"B {awe} two births 0+10|6+20, qy none/{{25:2024,26:2026}}/{{25:2024}}", lambda a=awe: one(fm(a, {2026: 6}, {2025: 10, 2026: 20})) + " / " + one(fm(a, {2026: 6}, {2025: 10, 2026: 20}, {2025: 2024, 2026: 2026})) + " / " + one(fm(a, {2026: 6}, {2025: 10, 2026: 20}, {2025: 2024})))]
    p = lambda a, w, **k: {"age": 34, SPP + "_average_weekly_earnings": a, SPP + "_continuous_employment": True, SPP + "_paid_weeks": w, **k}
    pay = lambda d: show(sim([d]), [SPP + "_received"], (2025, 2026, 2027))
    L += [("SPP 126 1|1", lambda: pay(p(126, {2025: 1, 2026: 1}))), ("SPP 126 2|2 two births", lambda: pay(p(126, {2025: 2, 2026: 2}))), ("SPP 126 1|1 two births (one week each) qy26", lambda: pay(p(126, {2025: 1, 2026: 1}, **{SPP + "_qualifying_year": {2026: 2026}}))),
          ("SPP 500 1|1", lambda: pay(p(500, {2025: 1, 2026: 1}))),
          ("AWE entered in both years 500|480 6+10|23", lambda: one(fm({2025: 500, 2026: 480}, {2025: 6}, {2025: 10, 2026: 23}))),
          ("AWE only in 2026 125, 1|32", lambda: one(fm({2026: 125}, {2025: 6}, {2025: 1, 2026: 32}, emp={2026: True}))),
          ("neighbour gives weeks in both years; 125 mother", lambda: one(fm(125, {2025: 6}, {2025: 1, 2026: 32}), fm(500, {2025: 6}, {2025: 33}))),
          ("cash 2025, weeks 2026", lambda: one(fm(500, None, {2026: 23}, **{SMP: {2025: 4571.8}}))),
          ("weeks 2025, cash 2026", lambda: one(fm(500, {2025: 6}, {2025: 10}, **{SMP: {2026: 4469.36}}))),
          ("ShPP: mother 14 weeks facts + 4080.72 cash", lambda: one(fm(500, 6, 8, **{SMP: 4080.72}))),
          ("ShPP: mother 14 weeks; father ShPP as SPP cash 4000 + facts 2 weeks", lambda: show(sim([fm(500, 6, 8), p(500, 2, **{SPP: 4000})], homes=[[0, 1]]), [SMP + "_received", SPP + "_received", "employment_benefits"], (2025, 2026)))]
    table(L)

def reload(s, y, how):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        d = UKSingleYearDataset.from_simulation(s, y) if how == "single" else s.to_input_dataframe()
        n = Simulation(dataset=d)
        ws = [str(x.message)[:150] for x in w if "LeftOut" in type(x.message).__name__]
    return n, ws

def test_reload():
    L = []
    cases = {"full SMP26, MA25": [fm(500, {2026: 6}, {2026: 33}, **{MA: M25})], "cash SMP25, weeks26": [fm(500, {2026: 6}, {2026: 33}, **{SMP: {2025: 5000}})],
             "125 a week 6+1|32": [fm(125, {2025: 6}, {2025: 1, 2026: 32})], "500 6+10|23": [fm(500, {2025: 6}, {2025: 10, 2026: 23})],
             "cash SMP25, weeks26=0": [{"age": 32, SMP: {2025: 5000}, SMP + "_later_weeks": {2026: 0}}], "split omission": [fm(500, {2026: 6}, {2026: 33}, **{SMP: {2025: 5000}}), {"age": 30, SMP: {2025: 5000}}],
             "MA25 only": [{"age": 32, MA: M25}]}
    for k, c in cases.items():
        def run(c=c):
            s = sim(c); a = show(s, S, (2025, 2026)); out = ["now " + a]
            for how, y in (("single", 2025), ("single", 2026), ("frame", 0)):
                try:
                    n, w = reload(s, y, how); out.append(f"{how}{y or ''} " + show(n, S, (2025, 2026) if y != 2026 else (2026,)) + (f" WARN {w}" if w else ""))
                except Exception as e: out.append(f"{how}{y}: {type(e).__name__} {str(e)[:120]}")
            return "\n     ".join(out)
        L.append((k, run))
    table(L)

def test_datasets():
    f = {SMP + "_average_weekly_earnings": {2025: [500., 0.]}, SMP + "_continuous_employment": {2025: [True, False]}, SMP + "_earnings_related_weeks": {2025: [0., 0.], 2026: [6., 0.]}, SMP + "_later_weeks": {2025: [0., 0.], 2026: [33., 0.]}}
    core = lambda e, y=(2025, 2026, 2027): show(Simulation(dataset=Core(e)), S[:2] + ["employment_benefits"], y)
    def single():
        t = {"person_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2], "age": [32, 30], SMP: [0., 5000.], SMP + "_average_weekly_earnings": [500., 0.], SMP + "_continuous_employment": [True, False],
             SMP + "_earnings_related_weeks": [6., 0.], SMP + "_later_weeks": [33., 0.], MA: [0., 7000.]}
        ds = UKSingleYearDataset(person=pd.DataFrame(t), benunit=pd.DataFrame({"benunit_id": [1, 2]}), household=pd.DataFrame({"household_id": [1, 2], "region": ["LONDON"] * 2, "household_weight": [1., 1.], "council_tax": [0., 0.], "rent": [0., 0.], "tenure_type": ["RENT_PRIVATELY"] * 2}), fiscal_year=2025)
        s = Simulation(dataset=ds); return show(s, S, (2025, 2026, 2030))
    def single_later():
        t = {"person_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2], "age": [32, 30], SMP: [5000., 5000.], MA: [7300.02, 7000.]}
        ds = UKSingleYearDataset(person=pd.DataFrame(t), benunit=pd.DataFrame({"benunit_id": [1, 2]}), household=pd.DataFrame({"household_id": [1, 2], "region": ["LONDON"] * 2, "household_weight": [1., 1.], "council_tax": [0., 0.], "rent": [0., 0.], "tenure_type": ["RENT_PRIVATELY"] * 2}), fiscal_year=2025)
        s = Simulation(dataset=ds)
        for n, v in ((SMP + "_average_weekly_earnings", [500., 0.]), (SMP + "_continuous_employment", [True, False]), (SMP + "_earnings_related_weeks", [6., 0.]), (SMP + "_later_weeks", [33., 0.])): s.set_input(n, 2026, np.array(v))
        return show(s, S, (2025, 2026))
    def sub():
        s = sim([fm(500, {2025: 6}, {2025: 10, 2026: 23}), {"age": 30}]); c = s.clone(); c.set_input(SMP + "_later_weeks", 2026, np.array([20., 0.]))
        return show(s, S[:1], (2025, 2026)) + " clone " + show(c, S[:1], (2025, 2026))
    table([("D1 core MA25, full weeks 26", lambda: core({**f, MA: {2025: [7300.02, 7000.]}})), ("D2 core cash25 both, full weeks 26 person 1", lambda: core({**f, SMP: {2025: [5000., 5000.]}})),
           ("D3 single facts+cash+MA", single), ("D4 single cash/MA25 then set weeks 26", single_later), ("D5 clone", sub),
           ("D6 core + reform", lambda: show(Simulation(dataset=Core(f), reform={"gov.hmrc.statutory_maternity_pay.flat_rate": {"2026": 250}}), S[:1], (2025, 2026)))])

UP = lambda x: x.quantize(D("0.01"), rounding=ROUND_CEILING)
LEL = {2014: 111, 2015: 112, 2016: 112, 2017: 113, 2018: 116, 2019: 118, 2020: 120, 2021: 120, 2022: 123, 2023: 123, 2024: 123, 2025: 125, 2026: 129}
FLAT = {2015: "139.58", 2016: "139.58", 2017: "140.98", 2018: "145.18", 2019: "148.68", 2020: "151.20", 2021: "151.97", 2022: "156.66", 2023: "172.48", 2024: "184.03", 2025: "187.18", 2026: "194.32"}
def hand(y, awe, d1, d2, qy, cap1=42, cap2=231):
    awe = D(str(awe))
    if awe < LEL[qy or y]: return 0.0
    er = awe * D("0.9"); fl = min(er, D(FLAT[y])); t = D(0)
    for r, d, c in ((er, d1, cap1), (fl, d2, cap2)):
        d = min(d, c); t += (d // 7) * UP(r) + UP(r * (d % 7) / 7)
    return float(t)

@pytest.mark.parametrize("part", range(3))
def test_oracle(part):
    L = []
    for y in range(2015, 2027):
        if y % 3 != part: continue
        r = np.random.default_rng(500 + y); P, E, Q, C = [], [], [], []
        for i in range(400):
            lim = LEL[y]; awe = float(np.round(r.choice([lim, lim - .01, lim + .01, LEL[y - 1], r.uniform(90, 260), r.uniform(100, 1500), float(FLAT[y]) / .9]), 2))
            d1, d2, w = int(r.integers(0, 50)), int(r.integers(0, 250)), int(r.integers(0, 20)); qy = int(r.choice([0, y - 1, y]))
            P.append({"age": 32, "employment_income": float(r.choice([0, 9000, 30000])), SMP + "_average_weekly_earnings": awe, SMP + "_continuous_employment": True, SMP + "_earnings_related_weeks": d1 / 7, SMP + "_later_weeks": d2 / 7, SMP + "_qualifying_year": qy,
                      SPP + "_average_weekly_earnings": awe, SPP + "_continuous_employment": True, SPP + "_paid_weeks": w / 7, SPP + "_qualifying_year": qy})
            E.append(hand(y, awe, d1, d2, qy)); Q.append(hand(y, awe, 0, w, qy, cap2=14))
        s = sim(P, y); g = np.asarray(s.calculate(SMP + "_received", y), float); h = np.asarray(s.calculate(SPP + "_received", y), float)
        cash = sim([{"age": 32, "employment_income": p["employment_income"], SMP: e, SPP: q} for p, e, q in zip(P, E, Q)], y)
        bad = [(P[i][SMP + "_average_weekly_earnings"], round(g[i], 2), round(E[i], 2), round(h[i], 2), round(Q[i], 2)) for i in range(400) if abs(g[i] - E[i]) > .005 or abs(h[i] - Q[i]) > .005]
        dif = [f"{v[:12]}:{np.abs(np.asarray(s.calculate(v, y), float) - np.asarray(cash.calculate(v, y), float)).max():.2f}" for v in OUT if v in s.tax_benefit_system.variables and "tax_credit" not in v]
        L.append(f"{y} paid {(g > 0).sum()} smp {g.sum():.2f} hand {sum(E):.2f} mismatches {len(bad)} {bad[:4]} | max gap facts v cash " + " ".join(x for x in dif if not x.endswith(":0.00")))
    pytest.fail("\n" + "\n".join(L), pytrace=False)

def test_params():
    p = Simulation(situation=dict(people={"a": {"age": {2025: 30}}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"]}})).tax_benefit_system.parameters
    pytest.fail("\n" + " ".join(f"{y}:{p(f'{y}-04-30').gov.hmrc.statutory_maternity_pay.flat_rate:.2f}/{p(f'{y}-04-30').gov.dwp.tax_credits.means_test.statutory_parental_pay.weekly_rate:.2f}/{p(f'{y}-04-30').gov.hmrc.national_insurance.class_1.thresholds.lower_earnings_limit}" for y in range(2014, 2032) if y > 2014), pytrace=False)
