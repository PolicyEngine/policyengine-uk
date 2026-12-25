"""Throwaway reader test: made-up households only."""
import hashlib, random
import numpy as np, pytest
from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
PLACES = [("NORTH_WEST", "ENGLAND", None), ("WALES", "WALES", None), ("SCOTLAND", "SCOTLAND", None), ("NORTHERN_IRELAND", "NORTHERN_IRELAND", None),
          ("LONDON", "ENGLAND", "MERTON"), ("LONDON", "ENGLAND", "KINGSTON_UPON_THAMES"), ("SOUTH_EAST", "ENGLAND", "OXFORD"), ("LONDON", "ENGLAND", "NEWHAM"), ("LONDON", "ENGLAND", "WESTMINSTER")]
BEN = ["pension_credit", "guarantee_credit", "savings_credit", "housing_benefit", "income_support", "simulated_council_tax_reduction_benunit", "universal_credit"]
INC = ["pension_credit_income", "housing_benefit_applicable_income", "income_support_applicable_income", "council_tax_reduction_tax_deduction"]
YEARS = [2015, 2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2030]
N = 180

def make(year, seed, mode):
    """mode: none (no Class 3), zero (entered as 0), pos (entered as c)"""
    r = random.Random(seed * 1000 + year); s = {"people": {}, "benunits": {}, "households": {}}; info = []
    for h in range(N):
        reg, ctry, la = PLACES[h % 9]; mem = []
        for f in range(2 if h % 6 == 5 else 1):
            old = r.random() < .6; fam = []; c3h = 0; desc = []
            isup = (not old) and r.random() < .4
            for a in range(r.choice([1, 2])):
                p = f"p{h}_{f}_{a}"
                q = dict(age=r.choice([62, 67, 70, 80, 85]) if old else r.choice([19, 25, 30, 45, 60]))
                if q["age"] >= 66: q["state_pension"] = r.choice([0, 5200, 7000, 7800, 9000, 11000, 11600, 11973]); 
                if old: q["private_pension_income"] = r.choice([0, 0, 520, 2080, 6000])
                q["employment_income"] = r.choice([0, 0, 0, 2000, 8000, 12570, 13000, 20000] if not isup else [0, 1000, 3000, 5000])
                q["self_employment_income"] = r.choice([0, 0, 0, 0, -2000, 5000, 7320, 14000])
                q["spousal_maintenance_income"] = r.choice([0, 0, 0, 1200])
                c = r.choice([0, 0, 174.5, 907.4, 907.4, 957.0]); c3h += c
                sup = False; t = r.choice([0, 100, 500, 1500]); c2 = r.choice([c, c, -100, c])
                if mode == "sup": q["national_insurance"] = t; q["ni_class_3"] = c2
                if mode == "supnet": q["national_insurance"] = max(0, t - max(c2, 0))
                if mode == "pos": q["ni_class_3"] = c
                if mode == "zero": q["ni_class_3"] = 0
                if isup: q["income_support_reported"] = 1000; q["hours_worked"] = 208; q["employment_income"] = min(q["employment_income"], 5000)
                q["is_parent"] = not old
                s["people"][p] = {k: {year: v} for k, v in q.items()}; fam.append(p); desc.append({**{k: v for k, v in q.items() if v}, "c3": c, "sup": sup})
            if not old and r.random() < .6:
                p = f"c{h}_{f}"; s["people"][p] = {"age": {year: r.choice([1, 3, 9])}}; fam.append(p)
            b = {"members": fam, "would_claim_pc": {year: True}, "would_claim_uc": {year: r.random() < .25}, "claims_all_entitled_benefits": {year: True}, "would_claim_IS": {year: True}}
            s["benunits"][f"b{h}_{f}"] = b; mem += fam; info.append((h, reg, la, c3h, desc))
        hh = {"members": mem, "region": {year: reg}, "country": {year: ctry}, "savings": {year: r.choice([0, 0, 0, 12000, 20000])}, "council_tax": {year: r.choice([0, 1200, 2000])},
              "rent": {year: 7800}, "tenure_type": {year: "RENT_FROM_COUNCIL"}} 
        if la: hh["local_authority"] = {year: la}
        s["households"][f"h{h}"] = hh
    return s, info

def run(year, seed, mode, reform=None):
    s, info = make(year, seed, mode); sim = Simulation(situation=s, reform=reform)
    return {v: np.asarray(sim.calculate(v, year), float) for v in BEN + INC}, np.asarray(sim.calculate("household_net_income", year), float), info

def reform(y): return {"gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {f"{y}-01-01.2100-12-31": 0.2}}

def test_hash_without_class_3():
    out = []
    for y in YEARS:
        for m in ("none", "zero"):
            v, n, _ = run(y, 5, m); out.append(f"{y}{m}:" + hashlib.sha1(b"".join(np.round(x, 6).tobytes() for x in [*v.values(), n])).hexdigest()[:8] + f"/{int(sum((v[b] > 0).sum() for b in BEN))}")
    pytest.fail("HASHES " + " ".join(out[:12]) + "\n" + " ".join(out[12:]), pytrace=False)

@pytest.mark.parametrize("ref", [False, True])
def test_class_3_never_matters(ref):
    tab = {v: [0, 0, 0, 0.0, 0.0] for v in BEN + INC}; ex = []; got = 0
    for y in YEARS:
        try: rf = reform(y) if ref else None; a, na, info = run(y, 9, "pos", rf); b, nb, _ = run(y, 9, "zero", rf)
        except Exception as e:
            pytest.fail("ERR " + repr(e)[:600], pytrace=False)
        for i, (h, reg, la, c, d) in enumerate(info):
            sup = any(x["sup"] for x in d)
            for v in BEN + INC:
                got += b[v][i] > 0 and v in BEN
                if sup: continue
                x = a[v][i] - b[v][i]; tab[v][0] += 1; tab[v][1] += x > .02; tab[v][2] += x < -.02; tab[v][3] = max(tab[v][3], x); tab[v][4] = min(tab[v][4], x)
                if abs(x) > .02 and v in BEN and len(ex) < 14: ex.append((y, reg, la, v, round(b[v][i], 2), round(a[v][i], 2), d))
    pytest.fail(f"C3 ref={ref} positive awards {got}\n" + "\n".join(f"{k}: n {t[0]} up {t[1]} down {t[2]} max {t[3]:.4f} min {t[4]:.4f}" for k, t in tab.items()) + "\n" + "\n".join(str(e)[:390] for e in ex), pytrace=False)

def test_supplied_total():
    """Entered total t beside Class 3 c must act as an entered total of max(0, t - max(c, 0))."""
    tab = {v: [0, 0, 0.0] for v in BEN + INC}; ex = []
    for y in (2015, 2019, 2022, 2024, 2025, 2027):
        a, _, info = run(y, 21, "sup"); b, _, _ = run(y, 21, "supnet")
        for v in BEN + INC:
            d = np.abs(a[v] - b[v]); tab[v][0] += len(d); tab[v][1] += int((d > .02).sum()); tab[v][2] = max(tab[v][2], float(d.max()))
            for i in np.where(d > .02)[0][:1]:
                if len(ex) < 8: ex.append((y, info[i][1], info[i][2], v, a[v][i], b[v][i], info[i][4]))
    pytest.fail("SUPPLIED\n" + "\n".join(f"{k}: {t}" for k, t in tab.items()) + "\n" + "\n".join(str(e)[:390] for e in ex), pytrace=False)
