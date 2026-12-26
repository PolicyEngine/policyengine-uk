"""Throwaway check; not for the pull request."""
import collections, json, os, shutil, subprocess, sys, runpy
from datetime import date, timedelta
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent; ROOT = HERE.parents[1]
YEARS = [int(x) for x in "2020,2023,2026,2028".split(",")]; SEED = 12
Q = "tax_free_childcare_eligible_declaration_periods"; NET = "household_net_income"; T, U, G = "tax_free_childcare", "universal_credit", "childcare_grant"
def profile(rng, y):
    pick = lambda x, p=None: x[int(rng.choice(len(x), p=p))]
    reg = pick(["LONDON", "NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"], [.3, .15, .3, .12, .13])
    def dis(a):
        if a < 16:
            o = [dict(dla_sc_category="LOWER"), dict(dla_sc_category="MIDDLE"), dict(dla_sc_category="HIGHER", dla_m_category="HIGHER"), dict(dla_m_category="LOWER")]
            if reg == "SCOTLAND" and y >= 2022: o += [dict(cdp_care_category="MIDDLE", has_transferred_to_cdp=True)] * 2
            return dict(pick(o))
        return dict(pick([dict(pip_dl_category="STANDARD"), dict(pip_dl_category="ENHANCED", pip_m_category="ENHANCED")]))
    def kid(old):
        b = date(y - int(rng.integers(11, 17) if old else rng.integers(0, 12)), int(rng.integers(1, 13)), int(rng.integers(1, 29)))
        if b > date(y, 4, 1): b = b.replace(year=y - 1) if b.year == y else b
        a = max(y - b.year - ((10, 6) < (b.month, b.day)), 0)
        d = dict(age=a, date_of_birth=int(b.strftime("%Y%m%d")), childcare_expenses=float(round(rng.uniform(1_000, 24_000))), is_parent=False, is_claimant_or_partner=False, employment_income=0.0)
        if old or rng.random() < .3:
            d.update(dis(a))
            if rng.random() < .15: d["is_disabled_for_benefits"] = True
        return d
    fams = []
    for f in range(1 + (rng.random() < .2)):
        both = rng.random() < .5; stu = SEED >= 10 or rng.random() < .22; mixed = both and rng.random() < .1; unfit = both and rng.random() < .12
        a = dict(age=int(rng.integers(21, 60)), hours_worked=float(pick([900, 1_900], [.25, .75])), is_parent=True, is_claimant_or_partner=True, employment_income=0.0, childcare_grant_full_time_student=bool(stu))
        if stu: a["childcare_grant_student_finance_eligible"] = True
        us = [a]
        if both:
            b = dict(age=int(rng.integers(67, 75)) if mixed else int(rng.integers(21, 60)), hours_worked=1_600.0, is_parent=True, is_claimant_or_partner=True, employment_income=float(round(rng.uniform(9_000, 30_000))), childcare_grant_full_time_student=bool(rng.random() < .06), childcare_grant_student_finance_eligible=True)
            if unfit: b.update(hours_worked=0.0, employment_income=0.0, uc_limited_capability_for_WRA=True, pip_dl_category="ENHANCED")
            if mixed and rng.random() < .5: b.update(hours_worked=0.0, employment_income=0.0, state_pension=float(rng.integers(5_000, 11_000)))
            us.append(b)
        for x in us:
            if rng.random() < .06: x["savings_interest_income"] = float(rng.integers(0, 4_000))
            if rng.random() < .06: x["carers_allowance_reported"] = 3_900.0
            if rng.random() < .08: x["employee_pension_contributions"] = float(rng.integers(0, 6_000))
        ks = [kid(rng.random() < .6) for _ in range(int(pick([1, 2, 3], [.45, .4, .15])))]
        for k in ks:
            if rng.random() < .05: k["would_claim_scp"] = False
        u = {}
        if SEED % 2 == 0: u[Q] = int(pick([0, 1, 2, 3, 4], [.1, .25, .25, .25, .15]))
        for c, p in (("would_claim_uc_childcare", .5 if stu else .12), ("would_claim_council_tax_reduction", .06), ("would_claim_uc_housing_costs_element", .06), ("would_claim_extended_childcare", .06), ("would_claim_targeted_childcare", .06), ("would_claim_child_benefit", .04)):
            if rng.random() < p: u[c] = False
        if SEED >= 10:
            u["would_claim_uc_childcare"] = False
            if rng.random() < .7: u.update(would_claim_uc=False)
        fams.append([us + ks, u])
    if rng.random() < .1: fams.append([[dict(age=int(rng.integers(70, 88)), state_pension=9_000.0, pip_dl_category=str(pick(["NONE", "ENHANCED"])))], {Q: 0} if SEED % 2 == 0 else {}])
    if rng.random() < .1: fams.append([[dict(age=int(rng.integers(19, 28)), employment_income=float(pick([0, 16_000])))], {Q: 0} if SEED % 2 == 0 else {}])
    hh = dict(region=reg, savings=float(pick([0, 0, 0, 5_000, 12_000])))
    if rng.random() < .65: hh.update(rent=float(round(rng.uniform(5_000, 26_000))), tenure_type=str(pick(["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])))
    if rng.random() < .8: hh["council_tax"] = float(round(rng.uniform(900, 3_500)))
    if SEED >= 10: hh["region"] = str(pick(["LONDON", "NORTH_WEST"]))
    return dict(families=fams, home=hh)
def with_pay(p, pay):
    p = json.loads(json.dumps(p)); p["families"][0][0][0]["employment_income"] = float(round(pay, 2)); return p
def closes(b, disabled):
    """Last day: Saturday of the week (from Sunday) of the 1 September after the 11th (16th) birthday."""
    a = 16 if disabled else 11; bd = date(b.year + a - 1 + 0, b.month, b.day) if False else date(b.year + a, b.month, b.day)
    s = date(bd.year if (bd.month, bd.day) < (9, 1) else bd.year + 1, 9, 1); return s + timedelta(days=(5 - s.weekday()) % 7)
@pytest.mark.parametrize("y", YEARS)
def test_margin(y, tmp_path):
    w = runpy.run_path(str(HERE / "zz_worker.txt")); ev = w["evaluate"]; rng = np.random.default_rng([4711, SEED, y])
    profs = [profile(rng, y) for _ in range(150)]; grid = np.arange(2_500, 105_001, 2_500.0); K = len(grid)
    homes = [with_pay(p, x) for p in profs for x in grid]
    c, f = ev(homes, y, False), ev(homes, y, True); dense = []; turning = 0
    aw = c[U].reshape(-1, K); tu = f[T].reshape(-1, K) - c[T].reshape(-1, K); dn = (f[NET] - c[NET]).reshape(-1, K); r2 = np.random.default_rng([5, SEED, y])
    for i, p in enumerate(profs):
        cut = set()
        for s in ((tu[i] > aw[i]) & (aw[i] > 0), dn[i] > 0, aw[i] > 0): cut |= set(np.flatnonzero(s[1:] != s[:-1]).tolist())
        turning += bool(cut)
        for k in sorted(cut)[:4]: dense += [with_pay(p, x) for x in r2.uniform(grid[k], grid[k + 1], 14)]
        dense += [with_pay(p, x) for x in r2.uniform(0, 110_000, 4)]
    m = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", m / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for z in (HERE / "zz_main").rglob("*.txt"): shutil.copy(z, m / "policyengine_uk" / str(z.relative_to(HERE / "zz_main"))[:-4])
    for z in (HERE / "zz_main" / "GONE").read_text().split(): (m / "policyengine_uk" / z).unlink()
    for z in ROOT.glob("*.toml"): shutil.copy(z, m)
    shutil.copy(HERE / "zz_worker.txt", tmp_path / "w.py"); json.dump(dense, open(tmp_path / "h.json", "w"))
    r = subprocess.run([sys.executable, str(tmp_path / "w.py"), str(tmp_path / "h.json"), str(y), str(tmp_path / "m.npz")], cwd=m, env=dict(os.environ, PYTHONPATH=str(m), OMP_NUM_THREADS="1"), capture_output=True, text=True)
    assert r.returncode == 0 and str(m) in r.stdout, r.stdout[-300:] + r.stderr[-500:]
    M = np.load(tmp_path / "m.npz"); N = ev(dense, y); C = ev(dense, y, False); L = []; n = len(dense)
    stu = np.array([any(x.get("childcare_grant_full_time_student") for F in d["families"] for x in F[0]) for d in dense])
    d = N[NET] - M[NET]; whd = "warm_home_discount"; dw = d + N[whd] - M[whd]; ded = N["uc_deductions"] - M["uc_deductions"]
    show = lambda i: " ".join(f"{k}:{M[v][i]:.2f}>{N[v][i]:.2f}" for k, v in dict(net=NET, tfc=T, uc=U, grant=G, whd=whd, scp="scottish_child_payment", col="cost_of_living_means_tested_payment", ctr="council_tax_benefit").items() if v in N and v in M.files)
    L.append(f"YEAR {y}: profiles {len(profs)} turning {turning} homes {n}; students {stu.sum()}; net up {(d > .02).sum()} down {(d < -.02).sum()}; forgoes main {(M[w['CH']] > 0).sum()} new {(N[w['CH']] > 0).sum()}; top-up>0 {(N[T] > 0).sum()}; choice differs {(abs(M[w['CH']] - N[w['CH']]) > 0).sum()}; claims entered: new below {(N[NET] < C[NET] - .02).sum()}")
    b = np.flatnonzero((d < -.02) & stu); L.append(f"student losers: no UC on either {int(((M[U][b] < .02) & (N[U][b] < .02)).sum())} of {len(b)}; with an award on main {int((M[U][b] > .02).sum())}; grant falls in {int((N[G][b] < M[G][b] - .02).sum())}")
    for tag, z, s in (("NET below main, no student", d, ~stu), ("NET below main, student", d, stu), ("NET+WHD below main (net not), no student", np.where(d < -.02, 0, dw), ~stu)):
        k = np.flatnonzero((z < -.02) & s); L.append(f"{tag}: {len(k)} worst {z[k].min() if len(k) else 0:.2f}")
        for i in k[np.argsort(z[k])][:2]: L.append(f"   {z[i]:.2f} {show(i)} " + json.dumps(dense[i])[:900])
    diy = (date(y + 1, 4, 6) - date(y, 4, 6)).days; idx = 0; bad = []; badg = []; mt = mg = cnt = gc = 0
    for i, h in enumerate(dense):
        for people, u in h["families"]:
            q = u.get(Q, 4) / 4; k = range(idx, idx + len(people)); idx += len(people); fam = sum(N["p|" + T][j] for j in k); share = 0
            for j, x in zip(k, people):
                if "date_of_birth" not in x: continue
                z = x["date_of_birth"]; b = date(z // 10000, z // 100 % 100, z % 100)
                D = any(N["p|" + v][j] > 0 for v in ("dla", "pip", "child_disability_payment", "adult_disability_payment", "is_disabled_for_benefits"))
                days = max(min((closes(b, D) - date(y, 4, 5)).days, diy), 0) / diy; s = min(q, days)
                want = min(.2 * x["childcare_expenses"], 4000 if D else 2000) * s
                if fam > 0:
                    cnt += 1
                    if abs(want - N["p|" + T][j]) > .02: bad.append((y, x["date_of_birth"], D, q, round(want, 2), round(float(N["p|" + T][j]), 2), round(float(M["p|" + T][j]), 2)))
                    if want > 0: share = max(share, s)
            gn = sum(N["p|" + G][j] for j in k); gm = sum(M["p|" + G][j] for j in k)
            if gn > 0 or gm > 0:
                sp = sum(x["childcare_expenses"] for j, x in zip(k, people) if N["p|childcare_grant_child_eligible"][j] and "childcare_expenses" in x)
                full = min(.85 * sp, max(N["p|childcare_grant_award_balance"][j] for j in k)); gc += 1; want = full * (1 - share)
                if abs(want - gn) > .05: badg.append((y, i, round(want, 2), round(float(gn), 2), round(float(gm), 2)))
                mg += abs(want - gm) > .05
    L.append(f"hand top-ups {cnt}, wrong {len(bad)} {bad[:4]}; hand grants {gc}, wrong {len(badg)} {badg[:4]}, main off {mg}")
    pytest.fail("\n".join(x[i:i + 390] for x in L for i in range(0, len(x), 390)), pytrace=False)
