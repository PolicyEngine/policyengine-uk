"""Throwaway: made-up homes, three versions compared. Fails on purpose to print."""
import json, multiprocessing, os, pathlib, pickle, shutil, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import numpy as np

BASE = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
YEARS = list(range(2017, 2031))
N = 56
Q = "tax_free_childcare_eligible_declaration_periods"
CH = "forgoes_universal_credit_for_tax_free_childcare"
V = ["tax_free_childcare", "universal_credit", "childcare_grant", CH]
F4 = ((0, 0), (0, 1), (1, 0), (1, 1))
RATES = {"care": {2017: 83.1, 2023: 101.75, 2026: 114.6}}
AMT = ("dla", "dla_sc", "pip", "dla_m", "pip_dl", "child_disability_payment", "cdp_care")


def draw(year, kind):
    """kind 0: categories, nothing entered; 1: one to three quarters; 2: part-year amounts."""
    r = np.random.default_rng([991, year, kind])
    pick = lambda *x: x[int(r.integers(len(x)))]
    amounts = kind == 2 or (kind == 1 and year % 2)
    name = AMT[year % len(AMT)]
    homes = []
    for h in range(N):
        region = pick("LONDON", "SOUTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND")
        nm = name
        if nm in ("child_disability_payment", "cdp_care") and (region != "SCOTLAND" or year < 2022): nm = "dla"
        fams = []
        for f in range(1 + (r.random() < 0.35)):
            student = r.random() < 0.3
            claims = r.random() < 0.65
            pay = float(r.uniform(11_000, 21_000)) if student else float(r.uniform(20_000, 72_000)) if r.random() < 0.9 else float(pick(99_999, 100_000, 100_001))
            a = dict(age=int(r.integers(23, 60)), employment_income=round(pay, 2), hours_worked=1900, is_parent=True, is_claimant_or_partner=True)
            if student: a.update(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
            if r.random() < 0.1: a["savings_interest_income"] = float(r.integers(50, 4000))
            if r.random() < 0.07: a["self_employment_income"] = -float(r.integers(200, 5000))
            ps = [a]
            if r.random() < 0.3: ps.append(dict(age=int(r.integers(23, 60)), employment_income=float(r.integers(9_500, 24_000)), hours_worked=1700, is_parent=True, is_claimant_or_partner=True))
            for c in range(int(pick(1, 1, 1, 2, 2, 3))):
                old = int(r.integers(*pick((200, 3800), (3900, 4500), (4300, 5900), (5700, 6200))))
                born = date(year, 10, 5) - timedelta(days=old)
                age = max(year - born.year - ((10, 6) < (born.month, born.day)), 0)
                k = dict(age=age, date_of_birth=int(born.strftime("%Y%m%d")), childcare_expenses=float(pick(0, 1_500, 4_000, 7_300, 10_000, 10_000.01, 13_000, 20_000, 24_000)), is_parent=False, is_claimant_or_partner=False)
                u = r.random(); note = "none"
                if u < 0.45:
                    if amounts:
                        note = "part"
                        k["_days"] = int(r.integers(1, 363)); k["_name"] = nm; k["_lev"] = float(r.random())
                    else:
                        note = "cat"
                        if region == "SCOTLAND" and year >= 2023:
                            k.update(dict(adp_daily_living_category=pick("STANDARD", "ENHANCED"), has_transferred_to_adp=True) if age >= 16 else dict(cdp_care_category=pick("LOWER", "MIDDLE", "HIGHER"), has_transferred_to_cdp=True))
                        elif age >= 16: k["pip_dl_category"] = pick("STANDARD", "ENHANCED")
                        else: k["dla_sc_category"] = pick("LOWER", "MIDDLE", "HIGHER")
                elif u < 0.5: note = "flag"; k["is_disabled_for_benefits"] = True
                if student and note != "none": k["childcare_grant_child_has_special_educational_needs"] = True
                k["_note"] = note
                ps.append(k)
            b = dict(would_claim_uc=bool(claims))
            if student: b["WTC_childcare_element"] = 0.0; b.update(dict(would_claim_uc_childcare=False) if claims else dict(uc_childcare_element=0.0))
            if kind == 1: b[Q] = int(pick(1, 2, 3))
            fams.append((ps, b))
        homes.append((region, float(r.integers(0, 15_000)) if r.random() < 0.4 else 0.0, fams))
    return homes


def level(name, year, x):
    """A weekly rate of the benefit, from the parameters."""
    from policyengine_uk.tax_benefit_system import system
    g = system.parameters(str(year)).gov
    d, p, c = g.dwp.dla, g.dwp.pip, g.social_security_scotland.child_disability_payment
    care = lambda z: [z.higher, z.middle, z.lower]
    o = {"dla": [a + b for a in care(d.self_care) + [0] for b in (d.mobility.higher, d.mobility.lower, 0) if a + b], "dla_sc": care(d.self_care), "dla_m": [d.mobility.higher, d.mobility.lower],
         "pip": [a + b for a in (p.daily_living.enhanced, p.daily_living.standard, 0) for b in (p.mobility.enhanced, p.mobility.standard, 0) if a + b], "pip_dl": [p.daily_living.enhanced, p.daily_living.standard],
         "child_disability_payment": [a + b for a in care(c.care) + [0] for b in (c.mobility.higher, c.mobility.lower, 0) if a + b], "cdp_care": care(c.care)}[name]
    return o[int(x * len(o))]


def situation(year, homes, force=None, flag=False):
    P, B, H = {}, {}, {}
    for h, (region, rent, fams) in enumerate(homes):
        mem = []
        for f, (ps, b) in enumerate(fams):
            ns = [f"p{h}_{f}_{i}" for i in range(len(ps))]
            for n, x in zip(ns, ps):
                P[n] = {k: {year: v} for k, v in x.items() if k[0] != "_"}
                if x.get("_note") == "part": P[n][x["_name"]] = {year: round(level(x["_name"], year, x["_lev"]) * x["_days"] / 7, 2)}
                if flag and x.get("_note") == "cat": P[n]["is_disabled_for_benefits"] = {year: True}
            b = {k: {year: v} for k, v in b.items()}
            if force is not None: b[CH] = {year: bool(force[f])}
            B[f"b{h}_{f}"] = dict(members=ns, **b); mem += ns
        H[f"h{h}"] = dict(members=mem, region={year: region}, rent={year: rent}, tenure_type={year: "RENT_PRIVATELY" if rent else "OWNED_OUTRIGHT"})
    return dict(people=P, benunits=B, households=H)


def job(a):
    from policyengine_uk import Simulation
    if a[0] == "one":
        _, i, spec = a
        s = Simulation(situation=spec["sit"]); y = spec["y"]
        g = lambda v: round(float(np.sum(s.calculate(v, y))), 2)
        d = {v: g(v) for v in V[:3] + ["household_net_income", "cost_of_living_support_payment", "scottish_child_payment"] if v in s.tax_benefit_system.variables}
        return a[:2], d
    year, kind, force, flag = a
    s = Simulation(situation=situation(year, draw(year, kind), force, flag))
    d = {v: np.asarray(s.calculate(v, year, map_to="benunit"), dtype=np.float64) for v in V}
    d["net"] = np.asarray(s.calculate("household_net_income", year), dtype=np.float64)
    d["ptfc"] = np.asarray(s.calculate("tax_free_childcare", year), dtype=np.float64)
    d["share"] = np.asarray(s.calculate("tax_free_childcare_child_share_of_year", year), dtype=np.float64)
    return a, d


def ones():
    o = []
    def add(label, y, region, kid, pay, uc, bu=None, adult=None, kids=None):
        ks = kids or [kid]
        P = {"a": {k: {y: v} for k, v in dict(age=39, employment_income=float(pay), hours_worked=1900, is_parent=True, is_claimant_or_partner=True, **(adult or {})).items()}}
        for i, k in enumerate(ks): P[f"k{i}"] = {a: {y: v} for a, v in dict(is_parent=False, is_claimant_or_partner=False, **k).items()}
        B = {k: {y: v} for k, v in dict(would_claim_uc=uc, **(bu or {})).items()}
        o.append(dict(label=label, y=y, sit=dict(people=P, benunits={"b": dict(members=list(P), **B)}, households={"h": dict(members=list(P), region={y: region})})))
    L = "LONDON"; M = dict(dla_sc_category="MIDDLE")
    add("body 13 DLA 6000", 2026, L, dict(age=13, childcare_expenses=6000., **M), 35000, False)
    add("b2015 DLA 3650", 2026, L, dict(age=11, date_of_birth=20150505, childcare_expenses=3650., **M), 35000, False)
    add("b2009 PIP 3650", 2026, L, dict(age=17, date_of_birth=20091005, childcare_expenses=3650., pip_dl_category="STANDARD"), 35000, False)
    add("5 DLA 15000", 2026, L, dict(age=5, childcare_expenses=15000., **M), 35000, False)
    k10 = dict(age=10, date_of_birth=20160505, childcare_expenses=20000.)
    add("10 cat 20000", 2026, L, dict(k10, **M), 35000, False)
    for x in (10119.20, 10118.21, 10118.19, 3988.40, 1534.): add(f"10 dla={x}", 2026, L, dict(k10, dla=x), 35000, False)
    add("OUT1 dla=1534 q1", 2026, L, dict(k10, dla=1534.), 35000, False, {Q: 1})
    add("dla=10119.2 q1", 2026, L, dict(k10, dla=10119.2), 35000, False, {Q: 1})
    k11 = dict(age=11, date_of_birth=20150505, childcare_expenses=20000.)
    add("OUT2 q1", 2026, L, k11, 35000, False, {Q: 1})
    add("OUT2 none", 2026, L, k11, 35000, False); add("OUT2 q4", 2026, L, k11, 35000, False, {Q: 4})
    add("2017 sib", 2017, L, None, 35000, False, kids=[dict(age=8, childcare_expenses=6000., **M), dict(age=10, childcare_expenses=6000.)])
    A = dict(age=13, date_of_birth=20130505, childcare_expenses=10000.)
    add("A 48000 UC", 2026, L, dict(A, **M), 48000, True)
    add("A 48000 UC flag", 2026, L, dict(A, is_disabled_for_benefits=True, **M), 48000, True)
    for pay, cost in ((51000, 2000.), (52000, 2000.), (53000, 2000.)):
        add(f"A0 {pay} UC {cost}", 2026, L, dict(A, **M, childcare_expenses=cost) if 0 else dict(dict(A, childcare_expenses=cost), **M), pay, True)
        add(f"A0 {pay} UC {cost} flag", 2026, L, dict(dict(A, childcare_expenses=cost), is_disabled_for_benefits=True, **M), pay, True)
    add("2023 SCO 48000 3yo", 2023, "SCOTLAND", dict(age=3, childcare_expenses=10000.), 48000, True)
    add("2022 42000 6yo", 2022, L, dict(age=6, childcare_expenses=10000.), 42000, True)
    add("2026 SCO 63000 2yo 14000", 2026, "SCOTLAND", dict(age=2, childcare_expenses=14000.), 63000, True)
    st = dict(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True); el = dict(WTC_childcare_element=0., uc_childcare_element=0.)
    add("student 2015", 2026, L, dict(age=11, date_of_birth=20150505, childcare_expenses=5200.), 14000, False, el, st)
    add("student 13 DLA", 2026, L, dict(age=13, childcare_expenses=5200., **M), 14000, False, el, st)
    add("student 13 DLA notfc", 2026, L, dict(age=13, childcare_expenses=5200., **M), 14000, False, dict(el, would_claim_tfc=False), st)
    add("student 2017 late opening 5yo", 2017, L, dict(age=9, date_of_birth=20080105, childcare_expenses=5200.), 14000, False, el, st)
    return [x for x in o if x['label'][0] in 'A' or 'student' in x['label'] or 'b2009' in x['label'] or 'OUT' in x['label']]


def run(out, full):
    import policyengine_uk
    print(policyengine_uk.__file__)
    jobs = [(y, k, None, False) for y in YEARS for k in range(3)] + [("one", i, s) for i, s in enumerate(ones())]
    if full == "1": jobs += [(y, 0, f, True) for y in YEARS for f in F4] + [(y, 2, f, False) for y in YEARS for f in F4]
    res = {}
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as ex:
        for f in [ex.submit(job, j) for j in jobs]:
            k, d = f.result(); res[k] = d
    pickle.dump(res, open(out, "wb"))


# The law, by date, apart from the model.
D = lambda n: date(n // 10000, n // 100 % 100, n % 100)
def ends(b, dis):
    lim = 16 if dis else 11
    bd = date(b.year + lim, b.month, 28 if (b.month, b.day) == (2, 29) else b.day)
    s = date(bd.year, 9, 1)
    if s <= bd: s = date(bd.year + 1, 9, 1)
    return s + timedelta(days=(5 - s.weekday()) % 7)
def starts(b, dis):
    o = [date(2018, 2, 14)]
    if b >= date(2013, 9, 1) or (dis and ends(b, True) >= date(2017, 4, 21)): o.append(date(2017, 4, 21))
    if b >= date(2013, 4, 1): o.append(date(2017, 7, 14))
    if b >= date(2011, 11, 24): o.append(date(2017, 11, 24))
    if b >= date(2009, 1, 15): o.append(date(2018, 1, 15))
    return min(o)


def analyse(M, C, R):
    out = []; P = out.append
    for i, s in enumerate(ones()):
        P(f"ONE {s['label']}: main {list(M[('one', i)].values())} change {list(C[('one', i)].values())}" + (f" repair {list(R[('one', i)].values())}" if R[('one', i)] != C[('one', i)] else ""))
    c = {}; add = lambda k, n=1: c.__setitem__(k, c.get(k, 0) + n)
    ex = {}; e = lambda k, x: ex.setdefault(k, []).append(x)
    for y in YEARS:
        a0 = date(y, 4, 6); a1 = date(y + 1, 4, 6); ny = (a1 - a0).days
        for kind in range(3):
            hs = draw(y, kind); m, n, z = (T[(y, kind, None, False)] for T in (M, C, R))
            fo = {f: C[(y, kind, f, kind == 0)] for f in F4} if kind != 1 else None
            b = p = 0
            for h, (region, rent, fams) in enumerate(hs):
                add(f"homes kind {kind}"); b0 = b; nf = len(fams)
                ks = [(D(x["date_of_birth"]), x["_note"] in ("cat", "flag")) for ps, _ in fams for x in ps if "_note" in x]
                sib = min(max(starts(q, d), q) for q, d in ks)
                moved = abs(n["net"][h] - m["net"][h]) > .005 or any(abs(n[v][b0:b0 + nf] - m[v][b0:b0 + nf]).max() > .005 for v in V)
                if moved: add(f"moved kind {kind} {region}")
                if kind == 1:
                    if moved: add("QUARTERS MOVED"); e("Q", (y, h))
                    if abs(z["net"][h] - m["net"][h]) > .005 or any(abs(z[v][b0:b0 + nf] - m[v][b0:b0 + nf]).max() > .005 for v in V): add("QUARTERS MOVED WITH THE REPAIR")
                    if (n["share"][p:p + sum(len(ps) for ps, _ in fams)] != m["share"][p:p + sum(len(ps) for ps, _ in fams)]).any(): add("QUARTER SHARE MOVED")
                else:
                    fs = [f for f in F4 if nf == 2 or f[1] == 0]
                    best = max(fs, key=lambda f: round(float(fo[f]["net"][h]), 2)); law = float(fo[best]["net"][h])
                    dm, dn, dz = (abs(float(T["net"][h]) - law) for T in (m, n, z))
                    stud = any(abs(fo[best]["childcare_grant"][i]) > .01 or m["childcare_grant"][i] > .01 or n["childcare_grant"][i] > .01 for i in range(b0, b0 + nf))
                    if dn > dm + .011:
                        add("NET FURTHER" + (" student" if stud else "")); e("NET" + (" student" if stud else ""), (y, kind, h, region, round(float(m["net"][h]), 2), round(float(n["net"][h]), 2), round(law, 2)))
                    if n["net"][h] > law + .011 and not stud: add("NET ABOVE LAW"); e("ABOVE", (y, kind, h, round(float(n["net"][h]), 2), round(law, 2)))
                    for v in V[:2]:
                        L = fo[best][v][b0:b0 + nf]
                        fm, fn, fz = (abs(T[v][b0:b0 + nf] - L).sum() for T in (m, n, z))
                        if fn > fm + .011: add(f"{v} further {'student' if stud else ''} kind {kind}"); e(v, (y, kind, h, region, [round(float(t), 2) for T in (m, n, z) for t in T[v][b0:b0 + nf]], [round(float(t), 2) for t in L], "net", round(float(m["net"][h]), 2), round(float(n["net"][h]), 2), round(law, 2)))
                        if fz > fm + .011: (add(f"{v} further with the repair {'student' if stud else ''} kind {kind}"), e("R" + v, (y, kind, h, region, [round(float(t), 2) for T in (m, n, z) for t in T[v][b0:b0 + nf]], [round(float(t), 2) for t in L], round(float(m["net"][h]), 2), round(float(n["net"][h]), 2), round(float(z["net"][h]), 2), round(law, 2))))
                    if (n[CH][b0:b0 + nf] != m[CH][b0:b0 + nf]).any(): add("choice moved")
                    if dz > dm + .011: (add("net further with the repair" + (" student" if stud else "")), e("Rnet", (y, kind, h, region, round(float(m["net"][h]), 2), round(float(n["net"][h]), 2), round(float(z["net"][h]), 2), round(law, 2))))
                    if abs(z["net"][h] - n["net"][h]) > .005: add("repair moves"); add("exact with the repair", int(dz < .011)); add("exact without it", int(dn < .011))
                    q = p
                    for i, (ps, bu) in enumerate(fams):
                        w = []
                        T = fo[(1, 1)]
                        for j, x in enumerate(ps, q):
                            if "_note" not in x: continue
                            born = D(x["date_of_birth"]); d = x["_note"] in ("cat", "flag"); last = ends(born, d); op = starts(born, d)
                            first = a0 if born >= op else max(sib, a0)
                            days = max((min(last + timedelta(days=1), a1) - first).days, 0)
                            t = min(x["childcare_expenses"] * .2, 4000 if d else 2000) * days / ny
                            if T["tax_free_childcare"][b0 + i] > 0 or t > 0 and T["ptfc"][q] < 0:
                                add("top-ups checked")
                                if abs(T["ptfc"][j] - t) > .011: add("TOP-UP OFF"); e("T", (y, kind, h, x, float(T["ptfc"][j]), t))
                            if days: w.append(((first - a0).days, max((a1 - last - timedelta(days=1)).days, 0), n["ptfc"][j] > .001))
                        gm, gn = float(m["childcare_grant"][b0 + i]), float(n["childcare_grant"][b0 + i])
                        if max(gm, gn) > .01 and n["tax_free_childcare"][b0 + i] > .001:
                            add("grants with a top-up")
                            for g in ([t for t in w if t[2]], w):
                                bef, aft = min(t[0] for t in g), min(t[1] for t in g)
                                ref = gm if gm > .01 else gn / ((bef + aft) / ny - 1 / 3) if (bef + aft) / ny > 1 / 3 else 0
                                for run_on in range(0, 153):
                                    L = ref * (bef + max(aft - run_on, 0)) / ny
                                    if abs(gn - L) > abs(gm - L) + .011: add("GRANT FURTHER"); e("G", (y, h, bef, aft, run_on, round(gm, 2), round(gn, 2), round(L, 2))); break
                        elif abs(gm - gn) > .01: add("grant moves without a top-up"); e("g0", (y, kind, h, gm, gn, [round(float(T[v][b0 + i]), 2) for T in (m, n) for v in V[:2]]))
                        q += len(ps)
                    if n["net"][h] < m["net"][h] - .011: add("loses" + (" student" if stud else "")); e("LOSE", (y, kind, h, round(float(m["net"][h]), 2), round(float(n["net"][h]), 2)))
                b += nf; p += sum(len(ps) for ps, _ in fams)
    cc = '; '.join(f'{k}={v}' for k, v in sorted(c.items()))
    for i in range(0, len(cc), 370): P('C ' + cc[i:i+370])
    for k, x in ex.items():
        P(f"{k}: {len(x)}")
        for t in x[:4]: P(f"  {k} {str(t)[:330]}")
    return "\n".join(out)


REPAIR = '''        # Universal Credit leaves out the lower disabled child amount for a
        # child who counts only through a benefit: weigh it as well.
        left_out = (
            is_paid_disability_benefit_all_year(person, period, parameters)
            & ~is_entered_as_disabled(person, period)
            & person("is_child_or_qualifying_young_person_for_universal_credit", period)
            & ~person("is_uc_claimant", period)
            & (person("uc_individual_disabled_child_element", period) == 0)
            & (person("uc_individual_severely_disabled_child_element", period) == 0)
        )
        uc = parameters(period).gov.dwp.universal_credit.elements.child
        missing = benunit.sum(left_out) * uc.disabled.amount * MONTHS_IN_YEAR
'''


def test_check():
    import pytest
    root = pathlib.Path(__file__).parents[2]
    subprocess.run(f"git fetch -q --depth 1 origin {BASE} && git worktree add -q --detach /tmp/mainco {BASE}", shell=True, check=True, cwd=root)
    shutil.copytree(root / "policyengine_uk", "/tmp/rep/policyengine_uk")
    f = pathlib.Path("/tmp/rep/policyengine_uk/variables/gov/dwp/universal_credit/child_element/disability/uc_individual_disabled_child_element.py")
    t = f.read_text()
    for a, b in (("from policyengine_uk.model_api import *\n", "from policyengine_uk.model_api import *\nfrom policyengine_uk.variables.gov.hmrc.tax_free_childcare._top_up import (\n    declares_for_part_of_year,\n    is_paid_disability_benefit_all_year,\n)\n"),
                 ("        disabled = (\n", "        on_benefit = is_paid_disability_benefit_all_year(\n            person, period, parameters\n        ) & ~person.benunit.project(\n            declares_for_part_of_year(person.benunit, period, parameters)\n        )\n        disabled = (\n            on_benefit\n            | ")):
        assert t.count(a) == 1, a
        t = t.replace(a, b)
    f.write_text(t)
    said = []; res = []
    for tree, full in (("/tmp/mainco", "0"), (str(root), "1"), ("/tmp/rep", "0")):
        o = "/tmp/out%d.pkl" % len(res)
        r = subprocess.run([sys.executable, __file__, o, full], cwd="/tmp", env=dict(os.environ, PYTHONPATH=tree), capture_output=True, text=True)
        said.append(r.stdout.strip()[-120:])
        if r.returncode: pytest.fail(tree + r.stderr[-3000:], pytrace=False)
        res.append(pickle.load(open(o, "rb")))
    pytest.fail(str(said) + "\n" + analyse(*res), pytrace=False)


if __name__ == "__main__": run(sys.argv[1], sys.argv[2])
