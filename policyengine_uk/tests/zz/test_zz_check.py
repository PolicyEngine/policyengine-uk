import os, shutil, subprocess, sys, collections
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from itertools import product
from pathlib import Path
import numpy as np, pytest
YEARS = [2017, 2019, 2024, 2025, 2026]; HAND = True
HERE = Path(__file__).parent; ROOT = HERE.parents[2]
T, U, W = "targeted_childcare_entitlement", "universal_childcare_entitlement", "extended_childcare_entitlement_total_per_child"
E = "extended_childcare_entitlement_per_child"; Q = "extended_childcare_entitlement_qualifying_child"
AP, SE, JA = (4, 1), (9, 1), (1, 1)
def attains(b, years=0, months=0):
    t = b.year * 12 + b.month - 1 + years * 12 + months; y, m = divmod(t, 12); d = b.day
    while True:
        try: return date(y, m + 1, d)
        except ValueError: return date(y + (m == 11), (m + 1) % 12 + 1, 1)
def law(b, y, defer):
    """(rate band, working hours, targeted age, universal age) in each term"""
    out = []
    start_school = date(b.year + 4 + ((b.month, b.day) >= SE), 9, 1)
    csa = min(d for yy in range(b.year + 5, b.year + 7) for d in (date(yy, 1, 1), date(yy, 4, 1), date(yy, 9, 1)) if d >= attains(b, 5))
    for s in (date(y, 4, 1), date(y, 9, 1), date(y + 1, 1, 1)):
        open_ = (s < start_school) or (defer and s < date(b.year + 7, 1, 1) and attains(b, 5) >= s)
        a3, a2, a9 = attains(b, 3) < s, attains(b, 2) < s, attains(b, 0, 9) < s
        h = 0
        if s >= date(2017, 9, 1) and a3: h = 30
        elif s >= date(2025, 9, 1): h = 30 if a9 else 0
        elif s >= date(2024, 9, 1): h = 15 if a9 else 0
        elif s >= date(2024, 4, 1): h = 15 if a2 else 0
        out.append((2 if a3 else 1 if a2 else 0, h * open_, a2 and not a3 and open_, a3 and open_))
    return out
def interval(amount, cap, terms):
    """every way (thirds of nothing, evenly, first, last...) to use a yearly amount in terms that can each hold cap"""
    k = [i for i, t in enumerate(terms) if t]; ways = []
    if not k: return None
    if amount > cap * len(k) + .02: return [[amount / len(k) if t else 0 for t in terms]]
    ways.append([amount / len(k) if t else 0 for t in terms])
    for order in ([*k], k[::-1], k[1:] + k[:1]):
        left, w = amount, [0, 0, 0]
        for i in order: w[i] = min(cap, left); left -= w[i]
        ways.append(w)
    return ways
def test_check(tmp_path):
    old = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", old / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in (HERE / "zz_main").rglob("*.txt"): shutil.copy(f, old / "policyengine_uk" / str(f.relative_to(HERE / "zz_main"))[:-4])
    for f in ROOT.glob("*.toml"): shutil.copy(f, old)
    for n in ("zz_worker", "zz_hand"): shutil.copy(HERE / f"{n}.txt", tmp_path / f"{n}.py")
    fix = tmp_path / "fix"; shutil.copytree(ROOT / "policyengine_uk", fix / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in ROOT.glob("*.toml"): shutil.copy(f, fix)
    c_ = fix / "policyengine_uk/utils/childcare.py"; t_ = c_.read_text(); k_ = "weights = np.where(weights.any(axis=0), weights, working)"; assert k_ in t_
    c_.write_text(t_.replace(k_, "weights = np.where(weights.any(axis=0), weights, 1)"))
    def go(job):
        root, tag, y = job; o = tmp_path / f"{tag}{y}.npz"
        cmd = [sys.executable, str(tmp_path / "zz_hand.py")] if y == 0 else [sys.executable, str(tmp_path / "zz_worker.py"), str(y), str(o)]
        r = subprocess.run(cmd, cwd=root, env=dict(os.environ, PYTHONPATH=str(root), OMP_NUM_THREADS="1"), capture_output=True, text=True)
        return y, tag, r.returncode, r.stdout, r.stderr[-700:]
    jobs = [(root, tag, y) for y in ([0] if HAND else []) + list(YEARS) for root, tag in ((old, "a"), (ROOT, "b"), (fix, "c"))]
    with ThreadPoolExecutor(4) as ex: done = list(ex.map(go, jobs))
    L = [f"{y}{t} rc{rc} {e}" for y, t, rc, o, e in done if rc]; L.append(str({o.strip()[-60:] for y, t, rc, o, e in done if y}))
    for y, t, rc, o, e in done:
        if y == 0: L += [f"HAND {dict(a='main', b='new ', c='fix ')[t]} {x}" for x in o.splitlines()]
    moved = collections.defaultdict(lambda: [0, 0.0, set()]); st = collections.defaultdict(lambda: np.zeros(8)); ex_ = []; tot = np.zeros(4, int)
    for y in YEARS:
        try: a, b, c3 = (np.load(tmp_path / f"{t}{y}.npz") for t in "abc")
        except Exception as e: L.append(f"{y} {e}"); continue
        if set(a.files) != set(b.files): L.append(f"{y} files {set(a.files) ^ set(b.files)}")
        born = b["born"]; tot += [int(b["homes"]), int(b["kid"].sum()), int(b["asked"]), int(b["bad"])]
        for k in b.files:
            if "|" not in k or k.startswith(("in|", "p|", "b|")): continue
            x, z = a[k], b[k]; d = (~((x == z) | (np.isnan(x) & np.isnan(z)))) if x.dtype.kind == "f" else x != z
            if d.any():
                m = moved[k]; m[0] += int(d.sum()); m[2].add(y)
                if x.dtype.kind in "fi": m[1] = max(m[1], float(np.abs(z.astype(float) - x)[d].max()))
        L_ = np.abs(b["late|E"] - b[f"T|{E}"]).max()
        if L_ > .011: L.append(f"{y} T set late differs from T entered by {L_:.2f}")
        L_ = np.abs(b["other|E"] - b[f"none|{E}"]).max()
        if L_ > 0: L.append(f"{y} last year's T moves this year by {L_:.2f}")
        rates = b["rates"]; used, fam = b["p|max_free_entitlement_hours_used"], b["b|maximum_extended_childcare_hours_usage"]
        for i in np.flatnonzero(b["kid"]):
            bd = date(int(born[i]) // 10000, int(born[i]) // 100 % 100, int(born[i]) % 100); t3 = law(bd, y, bool(b["p|early_years_school_start_deferred"][i])) if b["eng"][i] else [(0, 0, False, False)] * 3
            # family in the scheme? by the model with nothing supplied, on main, except 2017 school starters
            part = bool(a[f"none|extended_childcare_entitlement_eligible"][0] is not None and a["b|extended_childcare_entitlement_eligible"][i]) and not b["p|is_looked_after_by_local_authority"][i]
            hw = min(float(used[i]), float(fam[i])); val = lambda h, r: h * 38 / 3 * rates[r]
            work = [val(min(h, hw), r) * part for r, h, _, _ in t3]; ta, ua = [x[2] for x in t3], [x[3] for x in t3]
            capT, capU = val(min(15, float(used[i])), 1), val(min(15, float(used[i])), 2)
            st["Q"][0] += 1; st["Q"][1] += bool(b[f"none|{Q}"][i]) and not any(h for _, h, _, _ in t3)
            cT, cU = b["b|would_claim_targeted_childcare"][i], b["b|would_claim_universal_childcare"][i]
            ownU = [(capU if cU else min(capU, w)) * u for w, u in zip(work, ua)]
            tn = float(b[f"none|{T}"][i]); tt = [capT * t for t in ta] if cT else [min(capT, w) * t for t, w in zip(ta, work)]; ownT = tt if tn > 0 else [0, 0, 0]
            for sc in ("T0", "U0", "TU0", "T", "U", "TU", "Tbig"):
                inT, inU = (float(b[f"in|{sc}|{v}"][i]) if f"in|{sc}|{v}" in b.files else None for v in (T, U))
                wT = [ownT] if inT is None else interval(inT, capT, ta); wU = [ownU] if inU is None else interval(inU, capU, ua)
                five = b["p|age"][i] >= 5; g = st[sc + " age5" * bool(five)]
                for v, own, given in ((U, ownU, inU), (T, ownT, inT)):  # the amount not supplied, by law
                    if given is None:
                        g[6] += abs(float(a[f"{sc}|{v}"][i]) - sum(own)) > .02; bad = abs(float(b[f"{sc}|{v}"][i]) - sum(own)) > .02; g[7] += bad
                        if bad and not five and len(ex_) < 20: ex_.append(f"OWN {sc} {v[:9]} {y} born {born[i]} age {b['p|age'][i]} new {b[f'{sc}|{v}'][i]:.2f} law {sum(own):.2f} part {part}")
                m_, n_ = float(a[f"{sc}|{E}"][i]), float(b[f"{sc}|{E}"][i])
                if (inT and not any(ta)) or (inU and not any(ua)):  # an amount for hours the child has no right to in any term: by law nothing comes off
                    if part and any(work):
                        zt, zu = (0 if inT and not any(ta) else 1), (0 if inU and not any(ua) else 1)
                        lawful = sum(max(w - p_ * zt - q_ * zu, 0) for w, p_, q_ in zip(work, (wT or [[0] * 3])[0], (wU or [[0] * 3])[0])); f_ = float(c3[f"{sc}|{E}"][i]); h_ = st[sc + " no right"]
                        h_[0] += abs(m_ - n_) > .005; h_[1] += abs(n_ - lawful) < abs(m_ - lawful) - .02; h_[2] += abs(n_ - lawful) > abs(m_ - lawful) + .02; h_[3] += abs(f_ - lawful) > abs(m_ - lawful) + .02
                        h_[4] = max(h_[4], abs(m_ - lawful)); h_[5] = max(h_[5], abs(n_ - lawful)); h_[6] = max(h_[6], abs(n_ - lawful) - abs(m_ - lawful)); h_[7] = max(h_[7], abs(f_ - lawful) - abs(m_ - lawful))
                    continue
                g[7] += abs(float(c3[f"{sc}|{E}"][i]) - n_) > .005 and not (inT is None or inU is None)
                if wT is None: wT = [[inT * w / (sum(work) or 1) for w in work]]
                if wU is None: wU = [[inU * w / (sum(work) or 1) for w in work]]
                pts = [sum(max(w - p - q, 0) for w, p, q in zip(work, pt, pu)) for pt, pu in product(wT, wU)]; lo, hi = min(pts), max(pts)
                off = lambda x: max(lo - x, x - hi, 0); om, on = off(m_), off(n_)
                g[0] += abs(m_ - n_) > .005; g[1] += on < om - .02; g[2] += on > om + .02; g[3] += on > .03; g[4] = max(g[4], om); g[5] = max(g[5], on)
                if (on > .03 or on > om + .02) and not five and len(ex_) < 20: ex_.append(f"LAW {sc} {y} born {born[i]} age {b['p|age'][i]} used {used[i]} fam {fam[i]} claims {cT} {cU} in {inT} {inU} main {m_:.2f} new {n_:.2f} law {lo:.2f}-{hi:.2f} work {[round(w) for w in work]}")
    L.append(f"homes, children, results asked, not calculable: {tot}")
    L += ["MOVED " + ", ".join(f"{k.replace(chr(124), chr(58))[:40]} {m[0]}" for k, m in sorted(moved.items()) if not k.startswith(("T", "U")))]
    for k, m in ():  L.append(f"MOVED {k:62} {m[0]:4} most {m[1]:.2f} {min(m[2])}-{max(m[2])} ({len(m[2])})")
    for k, g in st.items(): L.append(f"STAT {k:5} E moved {g[0]:.0f} nearer {g[1]:.0f} further {g[2]:.0f} off-law now {g[3]:.0f}; largest off main {g[4]:.2f} now {g[5]:.2f}; other amount off-law main {g[6]:.0f} now {g[7]:.0f}")
    pytest.fail("\n".join(x[:420] for x in L + ex_), pytrace=False)
