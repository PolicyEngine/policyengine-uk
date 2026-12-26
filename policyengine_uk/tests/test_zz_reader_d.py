"""Throwaway comparison table. Not for merging."""
import hashlib, math, random
from collections import defaultdict
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.utils.scenario import Scenario

NEW = "maintenance_loan_care_leaver" in CountryTaxBenefitSystem().variables
OUT = ["maintenance_loan_household_income", "maintenance_loan", "travel_grant",
       "adult_dependants_grant", "childcare_grant", "parents_learning_allowance"]
HH = ["household_net_income", "gov_spending", "gov_balance"]
REG = ["NORTH_WEST", "LONDON", "SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
INC = [0, 5000, 8746, 9746, 12570, 15835.98, 15836, 20000, 25000, 25006.47, 39796, 39804.73, 42875, 60000, 100000]
MAXO = {"LIVING_WITH_PARENTS": (9118, 10757), "AWAY_IN_LONDON": (14135, 15415), "AWAY_OUTSIDE_LONDON": (10830, 12345)}
FIN = {"LIVING_WITH_PARENTS": (8579, 10255), "AWAY_IN_LONDON": (13096, 14447), "AWAY_OUTSIDE_LONDON": (10242, 11800)}


def homes(seed, n):
    r = random.Random(seed)
    hs = []
    for i in range(n):
        kind = ["single", "couple", "sponsor", "sponsor_dep", "loneparent", "couple_kids", "same_family", "two_students", "sponsor_loss", "pair_care"][i % 10]
        place = r.choice(list(MAXO))
        ben = r.random() < 0.4
        def st(age, **k):
            return dict(age=age, employment_income=r.choice(INC), maintenance_loan_in_higher_education=True,
                        maintenance_loan_living_arrangement=place, maintenance_loan_entitled_to_benefits=ben,
                        travel_grant_abroad_placement=True, travel_grant_eligible_expenses=2600, STUDENT=1, **k)
        def ad(age, **k):
            return dict(age=age, employment_income=r.choice(INC), **k)
        a = r.choice([18, 19, 20, 24, 25, 40, 59, 60, 70])
        y = r.choice([18, 19, 20, 24])
        if kind == "single": f = [[st(a)]]
        elif kind == "couple": f = [[st(a), ad(a + 1)]]
        elif kind == "sponsor": f = [[ad(50)], [st(y)]]
        elif kind == "sponsor_dep": f = [[ad(50)], [st(y, adult_dependants_grant_has_other_adult_dependant=True, adult_dependants_grant_other_adult_income=r.choice([0, 3796, 3797]))]]
        elif kind == "loneparent": f = [[st(a, is_parent=True), dict(age=4)]]
        elif kind == "couple_kids": f = [[st(a, is_parent=True), ad(a + 2, is_parent=True), dict(age=2), dict(age=9)]]
        elif kind == "same_family": f = [[ad(50), st(19)]]
        elif kind == "two_students": f = [[ad(50)], [st(19)], [st(21)]]
        elif kind == "sponsor_loss":
            f = [[dict(age=50, net_income=-60000.0)], [st(y, adult_dependants_grant_has_other_adult_dependant=True)]]
            for p in f[1]: p["net_income"] = float(p["employment_income"])
        else: f = [[st(26), st(27)]]
        hs.append((kind, r.choice(REG), f))
    return hs


def build(hs, year, mode, only_first=False):
    P, B, H, rows = {}, {}, {}, []
    for h, (kind, reg, fams) in enumerate(hs):
        mem = []
        for b, fam in enumerate(fams):
            nm = []
            for k, p in enumerate(fam):
                n = f"p{h}_{b}_{k}"; nm.append(n); q = {a: {year: v} for a, v in p.items() if a != "STUDENT"}
                if NEW and mode != "unset":
                    q["maintenance_loan_care_leaver"] = {year: bool(p.get("STUDENT")) and mode != "false"}
                    if mode == "early": q["maintenance_loan_academic_year_before_august"] = {year: bool(p.get("STUDENT"))}
                    if mode == "final": q["maintenance_loan_final_year"] = {year: bool(p.get("STUDENT"))}
                P[n] = q; rows.append((h, b, k, kind, reg, p, fam))
            B[f"b{h}_{b}"] = {"members": nm}; mem += nm
        H[f"h{h}"] = {"members": mem, "region": {year: reg}}
    return dict(people=P, benunits=B, households=H), rows


def run(hs, year, mode, **o):
    s, rows = build(hs, year, mode)
    sim = Simulation(situation=s, **o)
    return {v: np.asarray(sim.calculate(v, year), float) for v in OUT + HH}, rows


def dig(a):
    return hashlib.sha256(np.round(a, 2).astype("<f8").tobytes()).hexdigest()[:8]


def inc(p): return p.get("net_income", p.get("employment_income", 0))


def test_table():
    L = []
    hs = homes(97531, 300)
    for year in (2015, 2016, 2019, 2022, 2025, 2026, 2027, 2030):
        un, rows = run(hs, year, "unset")
        L.append(f"{year} unset " + " ".join(dig(un[v]) for v in OUT + HH))
        if not NEW: continue
        fa, _ = run(hs, year, "false")
        L.append(f"{year} false==unset {all(np.array_equal(fa[v], un[v]) for v in OUT + HH)}")
        for mode in ("true", "early", "final"):
            t, _ = run(hs, year, mode)
            d = defaultdict(lambda: [0, 0, 0.0, 0.0]); nonstudent = 0; wl = wa = na = nl = 0; ex = []
            for i, (h, b, k, kind, reg, p, fam) in enumerate(rows):
                for v in OUT:
                    x = t[v][i] - un[v][i]
                    if abs(x) > .01:
                        if not p.get("STUDENT") and v != OUT[0] : nonstudent += 1
                        e = d[(v, kind if reg not in REG[3:] else "NONENG")]
                        e[0 if x > 0 else 1] += 1; e[2] = max(e[2], x); e[3] = min(e[3], x)
                if not p.get("STUDENT"): continue
                eng = reg not in REG[3:]
                # loan by hand
                ex_ = year >= 2027 or (year == 2026 and mode != "early")
                if ex_ or not eng:
                    j = int(p["maintenance_loan_entitled_to_benefits"]); pl = p["maintenance_loan_living_arrangement"]
                    w = 0 if not eng else 4582 if p["age"] >= 60 else (FIN if mode == "final" else MAXO)[pl][j]
                    nl += 1
                    if abs(t["maintenance_loan"][i] - w) > .01: wl += 1; ex.append(("loan", kind, reg, p["age"], t["maintenance_loan"][i], w))
                # adult grant by hand: regs 44, 47, 103 and Sch 4 para 9
                other = p.get("adult_dependants_grant_other_adult_income", 0)
                dep = sum(inc(q) for q in fam if q is not p) + other
                hhinc = sum(inc(q) for q in fam)
                partner = kind in ("couple", "couple_kids", "pair_care") and p["age"] >= 25
                has = partner or (p.get("adult_dependants_grant_has_other_adult_dependant") and other <= 3796)
                g = 0
                if eng and has and dep <= 15835.98:
                    g = max(0, 3545 - max(0, dep - 8746) / 2 - (math.floor(round((hhinc - 39796) / 8.73, 6)) if hhinc > 39796 else 0))
                na += 1
                if abs(t["adult_dependants_grant"][i] - g) > .02: wa += 1; ex.append(("adg", kind, reg, p["age"], hhinc, dep, t["adult_dependants_grant"][i], round(g, 2)))
            # net income identity
            H = np.zeros(len(hs))
            for i, r_ in enumerate(rows): H[r_[0]] += sum(t[v][i] - un[v][i] for v in OUT[2:])
            dn = t["household_net_income"] - un["household_net_income"]; ds = t["gov_spending"] - un["gov_spending"]; db = t["gov_balance"] - un["gov_balance"]
            L.append(f"{year} {mode} loan wrong {wl}/{nl} adg wrong {wa}/{na} nonstudents moved {nonstudent} maxgap net {abs(dn-H).max():.2f} spend {abs(ds-H).max():.2f} bal {abs(db+H).max():.2f}")
            if ex: L.append("   " + "; ".join(map(str, ex[:4])))
            if mode == "true" and year in (2016, 2025, 2026) or year == 2026:
                for v in OUT:
                    t_ = " ".join(f"{k[1]}:+{e[0]}/-{e[1]}({e[2]:.0f},{e[3]:.0f})" for k, e in sorted(d.items()) if k[0] == v)
                    if t_: L.append(f"   {v[:22]} {t_}")
    pytest.fail("\n" + "\n".join(L))


@pytest.mark.skipif(not NEW, reason="branch only")
def test_edges():
    L = []
    P = "gov.dfe.maintenance_loans.care_leaver_income_ignored"
    def one(year, sc=None, **k):
        q = dict(age=20, maintenance_loan_in_higher_education=True, maintenance_loan_care_leaver=True, employment_income=80000,
                 maintenance_loan_living_arrangement="AWAY_IN_LONDON", maintenance_loan_entitled_to_benefits=False); q.update(k)
        s = dict(people={"a": {x: {year: v} for x, v in q.items()}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"], "region": {year: "LONDON"}}})
        o = {"scenario": Scenario(parameter_changes=sc)} if sc else {}
        sim = Simulation(situation=s, **o)
        return [round(float(sim.calculate(v, year)[0]), 2) for v in ("maintenance_loan", "adult_dependants_grant")]
    for y in (2015, 2016, 2017, 2025, 2026, 2027):
        for e in (False, True):
            for f in (False, True):
                L.append(f"{y} early={e} final={f} {one(y, maintenance_loan_academic_year_before_august=e, maintenance_loan_final_year=f)}")
    for y in (2015, 2016, 2025):
        L.append(f"reform {y} on from {y}: {one(y, {P: {str(y): True}})} final {one(y, {P: {str(y): True}}, maintenance_loan_final_year=True)}")
    L.append(f"reform off in 2026: {one(2026, {P: {'2026': False}})} final {one(2026, {P: {'2026': False}}, maintenance_loan_final_year=True)}")
    for hi in (39796, 39804.72, 39804.73, 39813.46, 70743.85, 70743.84, 80000):
        L.append(f"adg hh income {hi}: {one(2026, adult_dependants_grant_has_other_adult_dependant=True, employment_income=0, adult_dependants_grant_household_income=hi)[1]}")
    for di in (-100, 8746, 8746.5, 15835.97, 15835.98, 15835.99, 15836):
        L.append(f"adg dependants {di}: {one(2026, adult_dependants_grant_has_other_adult_dependant=True, employment_income=0, adult_dependants_grant_dependants_income=di)[1]}")
    # dependent adult entered in the student's family AND their income entered
    for own in (0, 3796, 9000):
        s = dict(people={"a": {k: {2026: v} for k, v in dict(age=30, maintenance_loan_in_higher_education=True, maintenance_loan_care_leaver=True, adult_dependants_grant_other_adult_income=own if own <= 3796 else 0, adult_dependants_grant_has_other_adult_dependant=True).items()}, "m": {"age": {2026: 55}, "employment_income": {2026: own}}},
                 benunits={"b": {"members": ["a"]}, "c": {"members": ["m"]}}, households={"h": {"members": ["a", "m"]}})
        L.append(f"dependant adult in own family {own}: {Simulation(situation=s).calculate('adult_dependants_grant', 2026).tolist()}")
    pytest.fail("\n" + "\n".join(L))
