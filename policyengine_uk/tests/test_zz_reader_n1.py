"""Throwaway comparison on made-up homes. Not for merging."""
import hashlib, math, random
from collections import Counter
from fractions import Fraction as Fr
import importlib.util, pathlib
import numpy as np, pytest
from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

def load(n):
    p = pathlib.Path(__file__).parent / "zz_main_n1" / f"{n}.py"
    s = importlib.util.spec_from_file_location("zz_main_" + n, p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
OLD_E = load("earnings").carers_allowance_earnings
OLD_W = load("weekly").carers_allowance_weekly_earnings_above_limit
class Old(Reform):
    def apply(self):
        self.replace_variable(OLD_E); self.replace_variable(OLD_W)

REGION = {"ENGLAND": "NORTH_WEST", "SCOTLAND": "SCOTLAND", "WALES": "WALES", "NORTHERN_IRELAND": "NORTHERN_IRELAND"}
LIMIT = {2015:110,2016:110,2017:116,2018:120,2019:123,2020:128,2021:128,2022:132,2023:139,2024:151,2025:196,2026:204,2027:204,2028:204,2029:204,2030:204,2031:204}
def limit(y):
    if y > 2026 and LIMIT[y] == 204:
        q = Simulation(situation={"people": {"a": {}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
        for z in range(2027, 2032): LIMIT[z] = float(q.tax_benefit_system.parameters(str(z)).gov.dwp.carers_allowance.earnings_limit) + 1e-9
    return round(LIMIT[y], 2)
def F(x): return Fr(str(round(float(x), 6)))
def person(r, y, kind):
    lim = limit(y)
    wk = Fr(str(lim)) + Fr(r.choice([-2000, -100, -1, 0, 0, 1, 1, 2, 5, 10, 20, 30, 60, 100, 200, 3000]), 100)
    div = Fr(7, 365 + (y % 4 == 3))
    p = {"age": r.choice([17, 25, 40, 45, 59, 60, 64, 65, 66, 67, 68, 71, 80]), "care_hours": r.choice([0, 34, 35, 40, 40, 40, 40])}
    care = r.choice([0, 0, 0, 500, 1000, 1234.56, 4000, 20000, -300]); emp = r.choice([0, 0, 0, 600, 1500.5]); prem = r.choice([0, 0, 0, 800, 2000.02])
    capd = Fr(2) if care >= 20000 else Fr(1); add = Fr(str(max(0, care))) if 0 < care < 20000 else Fr(0)
    share = {"trader": Fr(0), "employee": Fr(1), "both": Fr(r.randrange(5, 95), 100), "loss": Fr(1), "none": Fr(0)}[kind]
    pay = share * wk * 52 * capd; profit = (1 - share) * wk / div * capd
    if share > Fr(1, 2): pay += add + Fr(str(emp)) / 2 + Fr(str(prem)) / 2
    else: profit += add + Fr(str(prem)) / 2; pay += Fr(str(emp)) / 2 if share else 0
    if kind == "none": pay = profit = Fr(0)
    pen = lambda v: math.floor(v * 100 + r.choice([0, 0, 1])) / 100
    p["employment_income"] = pen(pay) if kind != "trader" else 0
    p["self_employment_income"] = r.choice([-500, -7000]) if kind == "loss" else pen(profit) if kind != "employee" else 0
    p["employee_pension_contributions"] = emp if p["employment_income"] else 0
    p["personal_pension_contributions"] = prem
    p["carers_allowance_care_charges"] = care
    p["state_pension"] = r.choice([0, 9000, 11000]) if p["age"] >= 67 else 0
    return p
KINDS = ["trader"] * 4 + ["both"] * 3 + ["employee"] * 2 + ["loss", "none"]
def homes(y, n):
    r = random.Random(y * 7919 + 3273); P, B, H, info = {}, {}, {}, []
    for h in range(n):
        c = r.choice(list(REGION)); shape = r.choice(["single", "single", "couple", "couple other", "two families"])
        ks = [r.choice(KINDS)] if shape == "single" else [r.choice(KINDS), r.choice(KINDS)]
        names = []
        for j, k in enumerate(ks):
            q = person(r, y, k); nm = f"h{h}p{j}"; names.append(nm); P[nm] = {a: {y: b} for a, b in q.items()}; info.append((h, c, shape, k, q))
        uc = r.random() < .5
        base = {"would_claim_uc": {y: uc}, "uc_housing_costs_element": {y: 6000}}
        if shape == "two families":
            for j, nm in enumerate(names): B[f"b{h}_{j}"] = {"members": [nm], **base}
        else:
            B[f"b{h}"] = {"members": names, **base}
            if shape != "single": B[f"b{h}"]["partners_care_for_same_severely_disabled_person"] = {y: shape == "couple"}
        H[f"h{h}"] = {"members": names, "region": {y: REGION[c]}, "council_tax": {y: 0}}
    return {"people": P, "benunits": B, "households": H}, info
def own(sim, y, info):
    """Annual and weekly pence over the limit from the rules, in exact fractions; None where pay tax is not a plain 20%."""
    p = sim.tax_benefit_system.parameters(str(y)).gov; ni = p.hmrc.national_insurance; out = []
    pa = F(p.hmrc.income_tax.allowances.personal_allowance.amount); lim = F(p.dwp.carers_allowance.earnings_limit)
    es = ni.class_1.employee_scale; pt, uel, m = F(es.components[1].threshold) * 52, F(es.components[2].threshold) * 52, F(es.components[1].rate)
    c4 = ni.class_4.contribution_scale; l4, u4, r4 = F(c4.components[1].threshold), F(c4.components[2].threshold), F(c4.components[1].rate); fl = F(ni.class_2.flat_rate)
    liab4 = sim.calculate("ni_class_4_liable", y); w2 = sim.calculate("ni_class_2_weeks", y)
    paid = np.round(np.asarray(sim.calculate("employment_income", y), float), 6); ssx = np.asarray(sim.calculate("salary_sacrifice_pension_ni_excess", y), float)
    months = [sim.calculate("ni_class_1_primary_liable", f"{y}-{k:02d}") for k in range(1, 13)]
    c2 = ni.class_2
    for i, (h, c, s, k, q) in enumerate(info):
        g = lambda n: Fr(str(q[n])); pay, prof = F(paid[i]) if y > 2028 else g("employment_income"), max(Fr(0), g("self_employment_income")); e, pr = g("employee_pension_contributions"), g("personal_pension_contributions")
        tx = max(Fr(0), pay - e - pa)
        if tx > 30000 or (tx > 0 and c == "SCOTLAND") or pay > uel: out.append(None); continue
        npay = pay - tx / 5 - m * max(Fr(0), pay + F(ssx[i]) - pt) * Fr(int(sum(x[i] for x in months)), 12) - e / 2
        l2 = prof > F(c2.lower_profits_threshold) if c2.lower_profits_threshold_applies else prof >= F(c2.small_profits_threshold)
        nprof = prof - max(Fr(0), prof - pa) / 5 - int(liab4[i]) * r4 * max(Fr(0), min(prof, u4) - l4) - (int(w2[i]) * fl if l2 else 0) - pr / 2
        if nprof < 0: npay += nprof; nprof = Fr(0)
        if npay < 0: nprof += npay; npay = Fr(0)
        nprof = max(Fr(0), nprof); left = max(Fr(0), g("carers_allowance_care_charges")) if c != "NORTHERN_IRELAND" else Fr(0)
        a = min(left, npay / 2); b = min(left - a, nprof / 2); npay -= a; nprof -= b
        wk = npay / 52 + nprof * 7 / (365 + (y % 4 == 3)); out.append((npay + nprof, max(Fr(0), Fr(math.floor(wk * 100), 100) - lim)))
    return out
V = ["carers_allowance_earnings", "carers_allowance_weekly_earnings_above_limit", "carers_allowance", "carer_support_payment", "income_tax"]
def run(y, sit, reform):
    s = Simulation(situation=sit, reform=reform); d = {v: np.asarray(s.calculate(v, y), float) for v in V}
    d["uc"] = np.asarray(s.calculate("universal_credit", y), float); d["net"] = np.asarray(s.calculate("household_net_income", y), float); return s, d

@pytest.mark.parametrize("years", [range(2015, 2019), range(2019, 2023), range(2023, 2028), range(2028, 2032)])
def test_table(years):
    L = []
    for y in years:
        sit, info = homes(y, 420); s, new = run(y, sit, None); _, old = run(y, sit, Old); hh = np.array([i[0] for i in info])
        o = own(s, y, info); fit = [i for i, x in enumerate(o) if x]
        ba = [i for i in fit if abs(float(o[i][0]) - new[V[0]][i]) > .006]; bw = [i for i in fit if abs(float(o[i][1]) - new[V[1]][i]) > .001]
        ex, xo = new[V[1]], old[V[1]]; dw = ex - xo; dc = new[V[2]] - old[V[2]]; dn = new["net"] - old["net"]
        h = hashlib.sha256(np.round(np.concatenate([old[v] for v in V]) , 1).tobytes()).hexdigest()[:8]; sm = [round(float(old[v].sum())) for v in V]
        L.append(f"{y} n={len(info)} old#{h} oldsum={sm} fit={len(fit)} badannual={len(ba)} badweek={len(bw)} oldbad={sum(abs(float(o[i][1])-xo[i])>.001 for i in fit)} annualmoved={(abs(new[V[0]]-old[V[0]])>.004).sum()} csp={(abs(new[V[3]]-old[V[3]])>.004).sum()} wk- {(dw<-.004).sum()} [{dw.min():.2f}] wk+ {(dw>.004).sum()} [{dw.max():.2f}]")
        wkm = Counter((info[i][3], info[i][1][:2], "care" if info[i][4]["carers_allowance_care_charges"] > 0 else "nocare") for i in np.where(abs(dw) > .004)[0]); up = Counter(info[i][3] + "/" + info[i][2] for i in np.where(dc > .005)[0]); dn_ = Counter(info[i][3] + "/" + info[i][2] for i in np.where(dc < -.005)[0])
        cor = Counter(k[0] + "." + k[2] for k in wkm.elements()); nat = Counter(k[1] for k in wkm.elements())
        lose = [f"h{j}:{dn[j]:.0f}" for j in np.where(dn < -.5)[0]][:6]
        L.append(f"  moved {dict(cor)} {dict(nat)} CA up {dict(up)} down {dict(dn_)} homes net- {(dn<-.5).sum()} net+ {(dn>.5).sum()} max {dn.max():.0f} min {dn.min():.0f} {lose}")
        th = lambda a: np.bincount(hh, a, minlength=hh.max() + 1); cn, co, tn, to_ = th(new[V[2]]), th(old[V[2]]), th(new[V[4]]), th(old[V[4]])
        wl = Counter(("CA total " + ("up" if cn[j] > co[j] + .5 else "down" if cn[j] < co[j] - .5 else "same")) + "/" + {i[0]: i[2] for i in info}[j] for j in np.where(dn < -.5)[0])
        L.append(f"  losing homes {dict(wl)} worst {[(round(float(dn[j])), round(float(cn[j]-co[j])), round(float(tn[j]-to_[j]))) for j in np.argsort(dn)[:3]]}")
        for i in (ba + bw)[:1] + [i for i in np.where(dw > .004)[0]][:1] + [i for i in np.where(dn[hh] == dn.min())[0] if dn.min() < -.5][:2]:
            L.append(f"  ! {info[i][1:4]} {list(info[i][4].values())} own={[round(float(z),4) for z in o[i]] if o[i] else None} new={new[V[0]][i]:.3f},{ex[i]:.2f},{new[V[2]][i]:.0f} old={old[V[0]][i]:.3f},{xo[i]:.2f},{old[V[2]][i]:.0f} net {dn[hh[i]]:.0f}")
    pytest.fail("TABLE\n" + "\n".join(L))

def one(y, people, reform=None, region="NORTH_WEST", couple=False, extra=None):
    P = {f"p{i}": {a: ({y: b} if not isinstance(b, dict) else b) for a, b in {"age": 45, "care_hours": 40, **q}.items()} for i, q in enumerate(people)}
    B = {"b": {"members": list(P), **(extra or {})}} if couple else {f"b{k}": {"members": [k]} for k in P}
    H = {"h": {"members": list(P), "region": {y: region}}} if couple else {f"h{k}": {"members": [k], "region": {y: region}} for k in P}
    s = Simulation(situation={"people": P, "benunits": B, "households": H}, reform=reform)
    return " ".join(f"{float(e):.2f}/{float(w):.2f}/{float(c):.0f}" for e, w, c in zip(*(s.calculate(v, y) for v in V[:3])))
def test_cases():
    e, t, pp, op, cc = "employment_income", "self_employment_income", "personal_pension_contributions", "employee_pension_contributions", "carers_allowance_care_charges"
    N = "gov.hmrc.national_insurance.class_1.employee_scale[1].rate"; CAP = "gov.dwp.carers_allowance.care_charges_maximum_share"; T = "gov.hmrc.national_insurance.class_1.employee_scale[1].threshold"
    five = [{e: 19001.34, op: 15756.62}, {e: 19001.34, op: 15000}, {e: 30000, t: 5, op: 35000}]
    C = {
     "desc trader+care": (2024, [{t: 8874.09, cc: 1000}, {t: 8874.10, cc: 1000}, {e: 8000, t: 4863.10, cc: 5000}, {e: 8000, t: 4863.11, cc: 5000}]),
     "desc employees": (2024, [{e: 10422.76, op: 1042.28, pp: 4098.20}, {e: 12570.40, pp: 9435.53}, {e: 12570.21, op: 9442.64, t: 3.66}]),
     "NI care": (2024, [{t: 8874.09, cc: 1000}, {t: 7874.09, cc: 1000}, {t: 7874.10, cc: 1000}], None, "NORTHERN_IRELAND"),
     "care cap 2x": (2024, [{t: 15748.18, cc: 99999}, {t: 15748.20, cc: 99999}, {e: 15705.02, cc: 99999}, {e: 15705.04, cc: 99999}, {t: 12000, cc: 99999}, {t: 12000, cc: -5}]),
     "care, loss, premium": (2024, [{e: 8852.52, t: -900, cc: 1000}, {e: 6000, t: 3000, pp: 8000, cc: 500}, {e: 0, t: 9000, op: 2000, cc: 126}]),
     "cap 0": (2024, [{t: 8874.09, cc: 1000}, {t: 7874.09, cc: 1000}], {CAP: {"2024": 0}}),
     "cap 1": (2024, [{e: 8000, t: 9000, cc: 9126}, {e: 8000, t: 9000, cc: 99999}], {CAP: {"2024": 1}}),
     "2030 taper care": (2030, [{t: 12000, cc: 500}, {e: 12000, cc: 500}, {e: 6000, t: 7000, cc: 4000}]),
     "NI rate 0 all year": (2025, five, {N: {"2025": 0}}),
     "NI rate 0 from Jul": (2025, five, {N: {"2025-07-01.2030-12-31": 0}}),
     "NI rate 0 from Apr": (2025, five, {N: {"2025-04-06.2026-04-05": 0}}),
     "NI PT 400 from Jul": (2025, five, {T: {"2025-07-01.2030-12-31": 400}}),
     "NI none": (2025, five),
     "NI entered Apr only": (2025, [{e: 19001.34, op: 15756.62, "ni_class_1_employee": {"2025-04": 100}}]),
     "NI income entered": (2025, [{e: 19001.34, op: 15756.62, "ni_class_1_income": 15000}]),
    }
    L = []
    for k, a in C.items():
        y, ppl, *rest = a; ref = rest[0] if rest else None; reg = rest[1] if len(rest) > 1 else "NORTH_WEST"
        new = one(y, ppl, ref, reg)
        def mk(ref):
            if ref is None: return Old
            return (ref, Old)
        try: old = one(y, ppl, mk(ref), reg)
        except Exception as x: old = "ERR " + repr(x)[:150]
        L.append(f"{k}: NEW {new} | OLD {old}")
    pytest.fail("CASES\n" + "\n".join(L))
