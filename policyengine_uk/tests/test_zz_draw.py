"""Throwaway comparison for a review: not for merging."""

import copy
import fcntl
import os
import pickle
import random
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

MAIN = "98de36814b36dac37efff326912e3e88970f6ad8"
CPS = "gov.contrib.cps.marriage_tax_reforms."
CB = "gov.contrib.conservatives.cb_hitc_household"
IT = CPS + "marriage_neutral_it.neutralise_income_tax"
MA = CPS + "expanded_ma.remove_income_condition"
SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
ALL = "2015-01-01.2045-12-31"
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST"]
STYLES = ["none", "head", "bothparents", "elderparent", "roles", "elderclaimant", "allfalse", "married", "status", "married+elderparent", "notmarried", "mixed"]
SHAPES = ["near", "gap", "gap", "grown19", "grown25", "threegen", "loneparent", "lonegrown", "teen", "kidincome", "flatgrown"]
PAY = [0, 9000, 20000, 30000, 38000, 45000, 52000, 61000, 70000, 85000, 120000]


def homes(seed, n, years, style):
    r = random.Random(seed)
    P, B, H, info = {}, {}, {}, []
    for h in range(n):
        shape = SHAPES[h % len(SHAPES)]
        how = r.choice(STYLES[:-1]) if style == "mixed" else style
        a = r.randint(24, 58)
        who = []  # tag, age, role, pay
        if shape in ("near", "kidincome", "grown19", "grown25", "threegen", "flatgrown"):
            a = max(a, 46) if shape in ("grown19", "grown25", "flatgrown") else a
            who = [("a", a, 1, r.choice(PAY)), ("b", max(18, a - r.randint(0, 15)), 1, r.choice(PAY))]
        elif shape == "gap":
            a = r.randint(42, 66)
            who = [("a", a, 1, r.choice(PAY)), ("b", a - r.randint(20, min(40, a - 20)), 1, r.choice(PAY))]
        elif shape == "teen":
            who = [("a", r.randint(18, 24), 1, r.choice(PAY[3:])), ("b", 17, 1, r.choice(PAY[:6]))]
        else:
            a = max(a, 47)
            who = [("a", a, 1, r.choice(PAY))]
        if shape == "threegen":
            who.append(("g", a + r.randint(22, 30), 0, r.choice(PAY[:6])))
        if shape == "grown19":
            who.append(("s", 19, 0, r.choice(PAY[:7])))
        if shape in ("grown25", "lonegrown"):
            who.append(("s", 25, 0, r.choice(PAY[:7])))
        for k in range(r.choice([1, 1, 2, 3])):
            who.append((f"k{k}_", r.choice([0, 1, 4, 7, 11, 14]) if shape == "teen" else r.choice([0, 1, 4, 7, 11, 15, 17]) if a > 36 else r.choice([0, 1, 4]), 0, 0))
        if shape == "teen":
            who[-1] = (who[-1][0], 0, 0, 0)
        couple = sum(w[2] for w in who) == 2
        names = []
        for i, (tag, age, role, pay) in enumerate(who):
            d = {"age": age, "employment_income": pay, "would_claim_scp": True}
            if tag[0] == "k" and shape == "kidincome":
                d["savings_interest_income"] = 45000
            if tag == "a" and r.random() < 0.3:
                d["savings_interest_income"] = 3000
            if tag == "b" and r.random() < 0.2:
                d["self_employment_income"] = r.choice([-6000, 8000])
            if how == "head":
                d["is_benunit_head"] = i == 0
            if how == "bothparents":
                d["is_parent"] = bool(role)
            if how in ("elderparent", "married+elderparent"):
                d["is_parent"] = i == 0
            if how == "roles":
                d["is_claimant_or_partner"] = bool(role)
            if how == "elderclaimant" and i == 0:
                d["is_claimant_or_partner"] = True
            if how == "allfalse":
                d["is_claimant_or_partner"] = False
            if how == "status":
                d["marital_status"] = "MARRIED" if role and couple else "SINGLE"
            P[f"{tag}{h}"] = {k: {y: v for y in years} for k, v in d.items()}
            names.append(f"{tag}{h}")
        u = {"would_claim_child_benefit": True, "child_benefit_opts_out": False, "would_claim_uc": r.random() < 0.5, "universal_credit": r.choice([0, 0, 0, 5000])}
        if h % 3 == 0:
            u["benunit_rent"] = 3000
        if how in ("married", "status", "married+elderparent"):
            u["is_married"] = couple
        if how == "notmarried":
            u["is_married"] = False
        B[f"u{h}"] = {"members": names, **{k: {y: v for y in years} for k, v in u.items()}}
        members = list(names)
        if shape == "flatgrown":
            P[f"z{h}"] = {"age": {y: 25 for y in years}, "employment_income": {y: 40000 for y in years}}
            B[f"v{h}"] = {"members": [f"z{h}"], "universal_credit": {y: 0 for y in years}}
            members.append(f"z{h}")
        H[f"h{h}"] = {"members": members, "region": {y: REGIONS[h % 5] for y in years}, "rent": {y: 6000 * (h % 2) for y in years}}
        info.append(dict(h=h, shape=shape, how=how, who=who, couple=couple, gap=who[0][1] - who[1][1] if couple else 0))
    return {"people": P, "benunits": B, "households": H}, info


KEYS = """CB_HITC income_tax marriage_allowance net_income adjusted_net_income scottish_child_payment child_benefit
household_net_income universal_credit pension_credit gov_balance winter_fuel_allowance national_insurance""".split()


MORE = """hbai_household_net_income household_tax household_benefits housing_benefit council_tax_benefit state_pension
is_claimant_or_partner is_hbai_dependent_child benefit_cap tax_credits child_tax_credit working_tax_credit income_support esa_income
jsa_income statutory_maternity_pay taxable_income tax personal_allowance benunit_rent uc_housing_costs_element tax_free_childcare""".split()


def table(sim, names, years):
    out = {}
    for y in years:
        for v in names:
            if v not in sim.tax_benefit_system.variables:
                continue
            try:
                out[v, y] = np.asarray(sim.calculate(v, y))
            except Exception as error:
                out[v, y] = np.array([type(error).__name__ + str(error)[:60]])
    return out


def job_draw(style, path):
    from policyengine_uk import Simulation

    years = [2016, 2022, 2026, 2028]
    s, _ = homes(4100 + STYLES.index(style), 55, years, style)
    out = {}
    out["more"] = table(Simulation(situation=copy.deepcopy(s)), MORE, years)
    out["law"] = table(Simulation(situation=copy.deepcopy(s)), KEYS, years)
    out["full"] = table(Simulation(situation=copy.deepcopy(s), reform={path: {ALL: True}}), KEYS, years)
    out["dated"] = table(Simulation(situation=copy.deepcopy(s), reform={path: {"2026": True}}), KEYS, years[::-1])
    return out


def thresholds(y):
    return (50000, 60000) if y < 2024 else (60000, 80000)


def show_draw(style, path, old, new):
    years = [2016, 2022, 2026, 2028]
    s, info = homes(4100 + STYLES.index(style), 55, years, style)
    index = {n: i for i, n in enumerate(s["people"])}
    units = {n: i for i, n in enumerate(s["benunits"])}
    lines = []
    same = lambda a, b: a.shape == b.shape and a.tobytes() == b.tobytes()
    lines.append(f"{style}: {len(info)} homes, further amounts without a reform: {sum(not same(old['more'][k], new['more'][k]) for k in new['more'])} of {len(new['more'])} differ {len(old['more'])}")
    lines.append(f"{style}: no reform differs from main in {sum(not same(old['law'][k], new['law'][k]) for k in new['law'])}/{len(new['law'])}; outside 2026 {sum(not same(new['law'][k], new['dated'][k]) for k in new['law'] if k[1] != 2026)}; inside {sum(not same(new['full'][k], new['dated'][k]) for k in new['law'] if k[1] == 2026)}; errors main {[k for k in old['full'] if old['full'][k].dtype.kind == 'U']} branch {[k for k in new['full'] if new['full'][k].dtype.kind == 'U']}")
    tot = [0, 0, 0, 0.0, 0.0, 0]
    kinds = {}
    nearer, further = set(), set()
    for t in info:
        me = [index[f"{w[0]}{t['h']}"] for w in t["who"]]
        for y in years:
            if path == CB:
                lo, hi = thresholds(y)
                ani = new["full"]["adjusted_net_income", y].astype(float)[me]
                cb = float(new["full"]["child_benefit", y][units[f"u{t['h']}"]])
                joint = sum(round(x, 2) for x, w in zip(ani, t["who"]) if w[2])
                pct = min(100, max(0, int((joint - lo) / (hi - lo) * 100 + 1e-6)))
                rule = int(pct / 100 * int(cb + 1e-3) + 1e-6)
                a = float(old["full"]["CB_HITC", y][me].sum())
                b = float(new["full"]["CB_HITC", y][me].sum())
                # the payer must be one of the couple
                pb = [t["who"][i][0] for i in np.flatnonzero(new["full"]["CB_HITC", y][me])]
                pa = [t["who"][i][0] for i in np.flatnonzero(old["full"]["CB_HITC", y][me])]
            else:
                if old["full"]["net_income", y].dtype.kind == "U" or new["full"]["net_income", y].dtype.kind == "U":
                    continue
                def shares(o):
                    n = o["full"]["net_income", y].astype(float)[me]
                    l = o["law"]["net_income", y].astype(float)[me]
                    return bool(np.abs(n - l).max() > 0.01)
                a, b = shares(old), shares(new)
                ta, tb = (o["full"]["income_tax", y].astype(float)[me].sum() for o in (old, new))
                may = t["couple"] and t["how"] not in ("notmarried",)
                pa = pb = []
                if a == b and abs(ta - tb) < 0.01:
                    tot[0] += 1
                    continue
                good = (b and may) or (not b and not may)
                a, b, rule = ta, tb, (min(ta, tb) if may else max(ta, tb))
                if good and abs(b - rule) > 0.01:
                    pass
            da, db = abs(a - rule), abs(b - rule)
            tot[0] += 1
            tot[5] += db > 1.01
            if db < da - 0.01:
                tot[1] += 1
                tot[3] = max(tot[3], da - db)
                nearer.add(t["h"])
            if db > da + 0.01:
                tot[2] += 1
                tot[4] = max(tot[4], db - da)
                further.add(t["h"])
            if abs(a - b) > 0.01 or db > 1.01 or pa != pb:
                k = (t["shape"], t["how"], "20+" if t["gap"] >= 20 else "", "further" if db > da + 0.01 else "nearer" if db < da - 0.01 else "same", ",".join(pa), ",".join(pb))
                c = kinds.setdefault(k, [0, None])
                c[0] += 1
                size = abs(db - da)
                if c[1] is None or size > c[1][0]:
                    c[1] = (size, y, a, b, rule, " ".join(f"{w[0]}{w[1]}:{w[3]}" for w in t["who"]))
    lines.append(f"{style} RESULTS {tot[0]} nearer {tot[1]} (homes {len(nearer)}, most {tot[3]:.0f}) further {tot[2]} (homes {len(further)}, most {tot[4]:.0f}); off the rule {tot[5]}")
    for k, c in sorted(kinds.items(), key=lambda x: (x[0][3], -x[1][1][0])):
        if k[3] != "same" or c[1][3] != c[1][4]:
            _, y, a, b, rule, who = c[1]
            lines.append(f" {'/'.join(k)} x{c[0]}: {y} main {a:.0f} branch {b:.0f} rule {rule:.0f} [{who}]")
    return lines


JOBS = {f"cb-{st}": (job_draw, (st, CB)) for st in STYLES}


def main_tree():
    root = "/tmp/zz-main"
    with open("/tmp/zz-main.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not os.path.exists(root + "/done"):
            subprocess.run(["git", "fetch", "--quiet", "--depth=1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
            os.makedirs(root)
            tar = subprocess.run(["git", "archive", MAIN], check=True, capture_output=True).stdout
            subprocess.run(["tar", "x", "-C", root], input=tar, check=True)
            open(root + "/done", "w").close()
    return root


def side(job, root):
    out = f"/tmp/zz-{job}-{os.path.basename(root)}.pickle"
    done = subprocess.run([sys.executable, os.path.abspath(__file__), job, out, root], cwd=root, env=dict(os.environ, PYTHONPATH=root), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    with open(out, "rb") as f:
        found = pickle.load(f)
    assert found["file"].startswith(root + "/"), found["file"]
    return found["result"], found["secs"]


def compare(job):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    root = main_tree()
    with ThreadPoolExecutor(2) as pool:
        (old, t0), (new, t1) = pool.map(lambda r: side(job, r), (root, here))
    lines = [f"JOB {job} secs {t0:.0f} {t1:.0f}"]
    if job[:3] in ("cb-", "it-"):
        return lines + show_draw(*JOBS[job][1], old, new)
    for k in list(new) + [k for k in old if k not in new]:
        lines.append(f"{k}: main {old.get(k)} | branch {new.get(k)}")
    return lines


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    sys.path[:] = [sys.argv[3]] + [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    import policyengine_uk

    began = time.time()
    fn, args = JOBS[sys.argv[1]]
    result = fn(*args)
    with open(sys.argv[2], "wb") as f:
        pickle.dump({"result": result, "file": policyengine_uk.__file__, "secs": time.time() - began}, f)
else:
    import base64
    import zlib

    import pytest

    @pytest.mark.parametrize("job", list(JOBS))
    def test_job(job):
        text = "\n".join(line[:1500] for line in compare(job))
        packed = base64.b64encode(zlib.compress(text.encode(), 9)).decode()
        tag = list(JOBS).index(job)
        pytest.fail("\n".join(f"Z{tag:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)), pytrace=False)
