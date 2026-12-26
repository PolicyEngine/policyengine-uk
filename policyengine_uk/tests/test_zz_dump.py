"""Throwaway: made-up homes, for comparing two versions."""
import base64, json, os, pathlib, pickle, subprocess, sys, zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import multiprocessing
import numpy as np

YEARS = list(range(2015, 2031))
HOMES = 90
Q = "tax_free_childcare_eligible_declaration_periods"
CH = "forgoes_universal_credit_for_tax_free_childcare"
FAM = ["tax_free_childcare", "universal_credit", "childcare_grant", CH, "tax_free_childcare_without_universal_credit"]
TAB = {2015: [21.8, 55.1, 82.3, 21.8, 57.45], 2016: [21.8, 55.1, 82.3, 21.8, 57.45], 2017: [22, 55.65, 83.1, 22, 58], 2018: [22.65, 57.3, 85.6, 22.65, 59.75], 2019: [23.2, 58.7, 87.65, 23.2, 61.2], 2020: [23.6, 59.7, 89.15, 23.6, 62.25], 2021: [23.7, 60, 89.6, 23.7, 62.55], 2022: [24.45, 61.85, 92.4, 24.45, 64.5], 2023: [26.9, 68.1, 101.75, 26.9, 71], 2024: [28.7, 72.65, 108.55, 28.7, 75.75], 2025: [29.2, 73.9, 110.4, 29.2, 77.05], 2026: [30.3, 76.7, 114.6, 30.3, 80]}
NAMES = ('dla', 'dla_sc', 'pip', 'child_disability_payment', 'pip_dl', 'dla')

def homes(year, entries, seed=71):
    r = np.random.default_rng([seed, year, entries])
    pick = lambda *x: x[int(r.integers(len(x)))]
    out = []
    for h in range(HOMES):
        region = pick("LONDON", "NORTH_EAST", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
        fams = []
        for f in range(1 + (r.random() < 0.3)):
            student = bool(r.random() < 0.35)
            claims = bool(r.random() < 0.55)
            pay = float(pick(14_000, 26_000, 34_000, 38_000, 41_000, 44_000, 47_000, 50_000, 55_000, 62_000, 75_000, 98_000)) + float(r.integers(0, 3000))
            if student: pay = float(r.integers(11_000, 22_000))
            ps = [dict(age=int(r.integers(24, 58)), employment_income=pay, hours_worked=1900, is_parent=True, is_claimant_or_partner=True)]
            if student: ps[0].update(childcare_grant_full_time_student=True, childcare_grant_student_finance_eligible=True)
            if r.random() < 0.08: ps[0].update(self_employment_income=float(-r.integers(500, 6000)))
            if r.random() < 0.1: ps[0].update(savings_interest_income=float(r.integers(100, 3000)))
            if r.random() < 0.35:
                ps.append(dict(age=int(r.integers(24, 58)), employment_income=float(r.integers(9_000, 30_000)), hours_worked=1700, is_parent=True, is_claimant_or_partner=True))
            for c in range(int(pick(1, 1, 2, 2, 3))):
                band = pick((0, 3900), (3800, 4300), (4300, 5700), (5700, 6300))
                born = date(year, 10, 5) - timedelta(days=int(r.integers(*band)) + 1)
                age = year - born.year - ((10, 6) < (born.month, born.day))
                age = max(age, 0)
                k = dict(age=age, date_of_birth=int(born.strftime("%Y%m%d")), childcare_expenses=float(pick(0, 2_500, 6_000, 10_000, 14_000, 22_000)), is_parent=False, is_claimant_or_partner=False)
                kind = r.random(); note = "none"
                old = age >= 16
                if entries >= 2:
                    # One kind of amount in each simulation: core gives 0 to a child left out.
                    lo, mi, hi, ml, mh = TAB[min(year, 2026)]
                    name = NAMES[year % 6]
                    if name == "child_disability_payment" and (region != "SCOTLAND" or year < 2021): name = None
                    single = name in ("dla_sc", "pip_dl")
                    rate = pick(mi, hi) if single else pick(mi, hi, mh, mi + ml, hi + mh, mi + mh) if name == 'pip' else pick(lo, mi, hi, mh, mi + ml, hi + mh, lo + ml, mi + mh)
                    if kind < 0.27 and year <= 2026 and name: k[name] = round(52 * rate, 2); note = "category" if rate == (hi if single else hi + mh) else "lowyear"
                    elif kind < 0.6 and name: k[name] = round(int(r.integers(1, 52)) * rate, 2); note = "part"
                elif kind < 0.27:
                    note = "category"
                    if region == "SCOTLAND" and year >= 2023: k.update(pick(dict(cdp_care_category="MIDDLE"), dict(cdp_care_category="LOWER", cdp_mobility_category="HIGHER")) if not old else dict(adp_daily_living_category="STANDARD")); k.update(has_transferred_to_adp=True) if old else k.update(has_transferred_to_cdp=True)
                    else: k.update(pick(dict(dla_sc_category="LOWER"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="HIGHER", dla_m_category="HIGHER")) if not old else dict(pip_dl_category=pick("STANDARD", "ENHANCED")))
                if kind < 0.6: pass
                elif kind < 0.7:
                    note = "generic"; k["is_disabled_for_benefits"] = True
                    if r.random() < 0.5 and entries < 2: k["dla_sc_category"] = "MIDDLE"
                elif kind < 0.73:
                    note = "blind"; k["is_blind"] = True
                if student and note in ("category", "generic", "part", "lowyear"): k["childcare_grant_child_has_special_educational_needs"] = True
                k["_note"] = note
                ps.append(k)
            if r.random() < 0.08: ps.append(dict(age=int(r.integers(18, 20)), employment_income=float(r.integers(0, 9000)), is_parent=False, is_claimant_or_partner=False))
            b = dict(would_claim_uc=claims)
            if r.random() < 0.05: b["would_claim_tfc"] = False
            if student and r.random() < 0.75: b.update(WTC_childcare_element=0.0); b.update(dict(would_claim_uc_childcare=False) if claims else dict(uc_childcare_element=0.0))
            if entries % 2: b[Q] = int(pick(1, 1, 2, 2, 3, 3, 4, 0))
            fams.append((ps, b))
        if r.random() < 0.06: fams.append(([dict(age=71, state_pension_reported=9000.0, is_parent=False, is_claimant_or_partner=True)], dict(would_claim_uc=False, **({Q: 0} if entries % 2 else {}))))
        out.append((region, float(r.integers(0, 14_000)) if r.random() < 0.4 else 0.0, fams))
    return out

def situation(year, hs, force=None, flag=False):
    P, B, H = {}, {}, {}
    for h, (region, rent, fams) in enumerate(hs):
        mem = []
        for f, (ps, b) in enumerate(fams):
            ns = [f"p{h}_{f}_{i}" for i in range(len(ps))]
            for n, x in zip(ns, ps): P[n] = {k: {year: v} for k, v in x.items() if k[0] != "_"}
            if flag:
                for n, x in zip(ns, ps):
                    if x.get("_note") == "category": P[n]["is_disabled_for_benefits"] = {year: True}
            b = dict(b)
            if force is not None: b[CH] = bool(force[min(f, 1)])
            B[f"b{h}_{f}"] = dict(members=ns, **{k: {year: v} for k, v in b.items()})
            mem += ns
        H[f"h{h}"] = dict(members=mem, region={year: region}, rent={year: rent}, tenure_type={year: "RENT_PRIVATELY" if rent else "OWNED_OUTRIGHT"})
    return dict(people=P, benunits=B, households=H)


def job(a):
    year, entries, force, flag, seed = a
    from policyengine_uk import Simulation
    s = Simulation(situation=situation(year, homes(year, entries, seed), force, flag))
    d = {v: np.asarray(s.calculate(v, year, map_to="benunit")).astype(np.float32) for v in FAM}
    d["net"] = np.asarray(s.calculate("household_net_income", year)).astype(np.float32)
    d["person"] = np.asarray(s.calculate("tax_free_childcare", year)).astype(np.float32)
    d["share"] = np.asarray(s.calculate("tax_free_childcare_child_share_of_year", year)).astype(np.float32)
    return a, d

def frozen_job(a):
    import importlib.util
    sp = importlib.util.spec_from_file_location("d", os.environ["ZZDATES"]); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return ("frozen", *a), m.drawn_families(*a)

SEED = 71
def run(out, full):
    import policyengine_uk
    print(policyengine_uk.__file__)
    jobs = [(y, e, None, False, SEED) for y in YEARS for e in range(4)]
    if full:
        F = ((0, 0), (0, 1), (1, 0), (1, 1))
        jobs += [(y, e, f, False, SEED) for y in YEARS for e in (0, 2) for f in F] + [(y, 0, f, True, SEED) for y in YEARS for f in F]
    fz = [(y, n) for y in (2017, 2022, 2023, 2026) for n in (1, 2, 3)]
    res = {}
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("spawn")) as ex:
        for f in [ex.submit(job, j) for j in jobs] + [ex.submit(frozen_job, j) for j in fz]:
            k, d = f.result(); res[k] = d
    pickle.dump(res, open(out, "wb"))

# ---- the law, worked out apart from the model
def last(born, dis):
    d = date(born.year + (16 if dis else 11) + ((born.month, born.day) >= (9, 1)), 9, 1)
    while d.weekday() != 5: d += timedelta(days=1)
    return d
def opening(born, dis):
    if born >= date(2013, 9, 1) or (dis and last(born, True) >= date(2017, 4, 21)): return date(2017, 4, 21)
    for a, b in ((date(2013, 4, 1), date(2017, 7, 14)), (date(2011, 11, 24), date(2017, 11, 24)), (date(2009, 1, 15), date(2018, 1, 15))):
        if born >= a: return b
    return date(2018, 2, 14)
def days(born, dis, opened, year):
    first = max(opened, date(year, 4, 6))
    if born >= opening(born, dis): first = date(year, 4, 6)
    return max((min(last(born, dis), date(year + 1, 4, 5)) - first).days + 1, 0)
def window(born, dis, opened, year):
    """Days from 6 April before the scheme opens to the child, and days after it closes."""
    if days(born, dis, opened, year) == 0 or year < 2017: return None
    first = date(year, 4, 6) if born >= opening(born, dis) else max(opened, date(year, 4, 6))
    return (first - date(year, 4, 6)).days, (date(year + 1, 4, 5) - min(last(born, dis), date(year + 1, 4, 5))).days
def dt(n): return date(n // 10000, n // 100 % 100, n % 100)

def analyse(M, N):
    o = []; P = o.append
    frozen = {}
    for k in M:
        if k[0] == "frozen":
            assert (np.float32(M[k]) == np.float32(N[k])).all(), k
            frozen.setdefault(str(k[1]), {})[str(k[2])] = [[round(float(x), 2) for x in r] for r in M[k]]
    P("frozen families equal on both, to the last digit")
    c = dict(part_fams=0, part_fams_diff=0, part_single_homes=0, part_single_net_diff=0, law_topups=0, law_topups_off=0, main_topups_off=0)
    off, moves, ex = [], {}, {}
    H = up = dn = 0; bynat = {}; byyear = {}; maxup = maxdn = (0,); noent = 0; bigs = []; alaw = alawf = 0; grantlaw = [0, 0]; partaward = [0, 0]; kindg = {}
    for y in YEARS:
        ny = (date(y + 1, 4, 6) - date(y, 4, 6)).days
        for e in range(4):
            hs = homes(y, e, SEED); m = M[(y, e, None, False, SEED)]; n = N[(y, e, None, False, SEED)]
            F = ((0, 0), (0, 1), (1, 0), (1, 1)); fo = {f: N[(y, e, f, False, SEED)] if e % 2 == 0 else n for f in F}
            fl = {f: N[(y, 0, f, True, SEED)] for f in fo} if e == 0 else fo
            b = p = 0
            for h, (region, rent, fams) in enumerate(hs):
                H += 1; b0 = b
                part_home = False; tags = []; low = 0.0; dm = 0.0; grant_moved = False
                allkids = []
                for ps, bu in fams:
                    for x in ps:
                        if "_note" in x: allkids.append((dt(x["date_of_birth"]), x["_note"] in ("category", "generic", "blind")))
                opened = min((max(opening(a, d), a) for a, d in allkids), default=None)
                for ps, bu in fams:
                    q = bu.get(Q)
                    ii = range(p, p + len(ps))
                    if q in (1, 2, 3):
                        part_home = True; c["part_fams"] += 1
                        same = all(m[v][b] == n[v][b] for v in FAM) and all(m["person"][i] == n["person"][i] and m["share"][i] == n["share"][i] for i in ii)
                        if not same: c["part_fams_diff"] += 1; off.append(("PART", y, h, [(v[:12], float(m[v][b]), float(n[v][b])) for v in FAM]))
                    else:
                        T = fo[(1, 1)]["tax_free_childcare"][b]
                        cover = 0; closing = False
                        for i, x in zip(ii, ps):
                            if "_note" not in x: continue
                            born = dt(x["date_of_birth"]); dis = x["_note"] in ("category", "generic", "blind")
                            sh = days(born, dis, opened, y) / ny
                            t = min(x["childcare_expenses"] * .2, 4000 if dis else 2000) * sh
                            if y < 2017: t = 0
                            if T > 0 and q != 0 and e % 2 == 0:
                                c["law_topups"] += 1
                                if abs(t - fo[(1, 1)]["person"][i]) > .02: c["law_topups_off"] += 1; off.append(("TOPUP", y, h, x, t, float(fo[(1, 1)]["person"][i])))
                                if t > 0 and sh > cover: cover = sh
                                if t > 0 and last(born, dis) < date(y + 1, 4, 5): closing = True
                        g, gm = float(n["childcare_grant"][b]), float(m["childcare_grant"][b])
                        if n["tax_free_childcare"][b] > 0 and max(g, gm) > .01:
                            every = [(window(dt(x["date_of_birth"]), x["_note"] in ("category", "generic", "blind"), opened, y), float(n["person"][i]) > .01) for i, x in zip(ii, ps) if "_note" in x]
                            every = [x for x in every if x[0]]
                            sides = [(min(a[0] for a in w), min(a[1] for a in w)) for w in ([x[0] for x in every], [x[0] for x in every if x[1]]) if w]
                            left = sum(sides[0]) / ny
                            full = gm if gm > .01 else g / (left - 1 / 3)
                            z = "main none" if gm < .01 else "main whole year"
                            grantlaw[0] += 1; kindg[z] = kindg.get(z, 0) + 1
                            if sides[0] != sides[-1]: kindg[z + ", sibling open longer"] = kindg.get(z + ", sibling open longer", 0) + 1
                            for before, after in sides:
                                for days_law in (before + max(0, after - 152), before + max(0, after - 91), before + after):
                                    L = full * days_law / ny
                                    if abs(g - L) > abs(gm - L) + .02: grantlaw[1] += 1; off.append(("GRANT", y, h, e, g, gm, round(L, 2), before, after, sides))
                    p += len(ps); b += 1
                if part_home:
                    if len(fams) == 1:
                        c["part_single_homes"] += 1
                        if m["net"][h] != n["net"][h]: c["part_single_net_diff"] += 1
                dnet = float(n["net"][h]) - float(m["net"][h])
                claims = any(bu.get("would_claim_uc") for _, bu in fams)
                kids = {x.get("_note") for ps, _ in fams for x in ps}
                fams_moved = [i for i in range(b0, b) if any(abs(float(m[v][i]) - float(n[v][i])) > .01 for v in FAM[:3])]
                if abs(dnet) > .01 or fams_moved:
                    i = fams_moved[0] if fams_moved else b0
                    d = [float(n[v][i]) - float(m[v][i]) for v in FAM[:3]]
                    key = " ".join(f"{a}{'+' if z > .01 else '-' if z < -.01 else '='}" for a, z in zip(("TFC", "UC", "GR"), d)) + (" cat" if "category" in kids else " nocat") + (" net+" if dnet > .01 else " net-" if dnet < -.01 else " net=")
                    key = ("entry " if part_home else "") + key
                    moves.setdefault(key, []).append((round(dnet, 2), y, region, h, e))
                    if dnet > .01: up += 1
                    if dnet < -.01: dn += 1
                    bynat[region] = bynat.get(region, 0) + 1; byyear[y] = byyear.get(y, 0) + 1
                if e % 2 == 0:
                    noent += 1
                    law = max(float(fo[f]["net"][h]) for f in fo); law2 = max(float(fl[f]["net"][h]) for f in fl)
                    for name, L in (("LAW", law), ("LAWFLAG", law2)):
                        a, z = abs(float(n["net"][h]) - L), abs(float(m["net"][h]) - L)
                        if a > z + .02: off.append((name, y, h, e, region, round(a, 2), round(z, 2), round(dnet, 2)))
                    if float(n["net"][h]) < law - .02: alaw += 1
                    if kids & {"part", "lowyear"} and "category" not in kids:
                        partaward[0] += 1; partaward[1] += bool(fams_moved)
    P(f"homes {H}; no 1-3 entry {noent}; net up {up} down {dn}; {c}")
    P(f"by nation {bynat}; by year {byyear}")
    P(f"grants checked against the law's least grant {grantlaw} {kindg}; homes with only part-year awards, moved {partaward}; homes below the best joint choice {alaw}")
    for k, v in sorted(moves.items(), key=lambda z: -len(z[1])): P(f"{len(v):4d} {k}: min {min(v)} max {max(v)}")
    kinds = {}; seen = {}; off.sort(key=lambda x: x[0])
    def few(x): seen[x[0]] = seen.get(x[0], 0) + 1; return seen[x[0]] <= 6
    for x in off: kinds[x[0]] = kinds.get(x[0], 0) + 1
    P(f"further from the law or off: {kinds}")
    for x in [x for x in off if few(x)]: P("OFF " + str(x)[:380])
    z = base64.b64encode(zlib.compress(json.dumps(frozen).encode(), 9)).decode()
    for i, j in enumerate(range(0, len(z), 380)): P(f"ZZ{i:03d}:{z[j:j+380]}")
    P(f"ZZEND {len(z)}")
    return "\n".join(o)

def test_compare():
    import pytest
    root = pathlib.Path(__file__).parents[2]; old = "/tmp/mainco"
    subprocess.run(f"git fetch -q --depth 1 origin 3099b82e2318560c8c168aa53ed5e04f21f2e03b && git worktree add -q --detach {old} 3099b82e2318560c8c168aa53ed5e04f21f2e03b", shell=True, check=True, cwd=root)
    env = dict(os.environ, ZZDATES=str(root / "policyengine_uk/tests/test_tax_free_childcare_dates.py"))
    said = []
    for tree, out, full in ((old, "/tmp/m.pkl", 0), (str(root), "/tmp/n.pkl", 1)):
        r = subprocess.run([sys.executable, __file__, out, str(full)], cwd=tree, env=dict(env, PYTHONPATH=tree), capture_output=True, text=True)
        said.append(r.stdout.strip()[-200:])
        if r.returncode: pytest.fail(tree + r.stderr[-3000:], pytrace=False)
    pytest.fail(str(said) + "\n" + analyse(pickle.load(open("/tmp/m.pkl", "rb")), pickle.load(open("/tmp/n.pkl", "rb"))), pytrace=False)

if __name__ == "__main__": run(sys.argv[1], int(sys.argv[2]))
