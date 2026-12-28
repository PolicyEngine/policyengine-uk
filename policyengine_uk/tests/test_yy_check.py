"""Throwaway comparison for a review: not for merging."""
import copy
import fcntl
import hashlib
import os
import pickle
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ONLY = lambda k: k == "ex" or (k[:3] == "cb-" and k[3:] in ("none headonly headall headyounger eldparent youngparent bothparents parentsall roles").split())
import random

STYLES = ["none", "headonly", "headall", "headyounger", "eldparent", "youngparent", "bothparents", "parentsall",
          "roles", "rolestrue", "roles+head", "allfalse", "eldclaimant", "married", "childflags", "oldesthead"]
SHAPES = ["pair", "grown", "grand", "kidincome", "lone", "teenpair", "lonegrown", "grown+grand", "pair", "schoolteen", "youngparent17"]
JOINT = [59000, 59999, 60000, 60199, 60200, 65000, 70000, 79799, 79800, 79999, 80000, 81000, 95000, 130000, 49999, 50000, 50100, 55000]
SHARE = [0, 0.25, 0.5, 0.75, 1]
OTHER = [0, 500, 8000, 25000, 40000, 62000, 85000]
YEARS = [2022, 2026, 2028]


def one(r, h, gap, shape, how):
    """who: (tag, age, couple, pay, savings, dependent child, in education)"""
    j, s = r.choice(JOINT), r.choice(SHARE)
    pa, pb = round(j * s), j - round(j * s)
    if shape == "teenpair":
        b = r.choice([16, 17, 18, 19])
        a = b + gap
    elif shape in ("grown", "lonegrown", "grown+grand"):
        b = r.randint(38, 45)
        a = b + gap
    elif shape == "schoolteen":
        b = r.randint(34, 45)
        a = b + gap
    elif shape == "youngparent17":
        b = r.choice([31, 32])
        a = b + gap % 3
    else:
        b = r.randint(20, 45)
        a = b + gap
    lone = shape in ("lone", "lonegrown")
    if lone:
        who = [("a", a, 1, j, 0, 0, 0)]
    else:
        who = [("a", a, 1, pa, 0, 0, 0), ("b", b, 1, pb, 0, 0, 0)]
    if "grown" in shape:
        g = r.randint(18, min(30, b - 16))
        school = g < 20 and r.random() < 0.5
        who.append(("s", g, 0, r.choice(OTHER[:3] if school else OTHER), 0, int(school), int(school)))
    if "grand" in shape:
        who.append(("g", a + r.randint(18, 30), 0, r.choice(OTHER[:5]), 0, 0, 0))
    if shape in ("schoolteen", "youngparent17"):
        who.append(("t", 17 if shape == "youngparent17" else r.choice([16, 17]), 0, r.choice([0, 500, 8000, 14000]), 0, 1, 1))
    for k in range(r.choice([1, 1, 2, 3, 4])):
        top = max(1, min(15, b - 16))
        who.append((f"k{k}", r.randint(0, top), 0, 0, r.choice([15000, 45000]) if shape == "kidincome" and k == 0 else 0, 1, 0))
    return dict(h=h, gap=0 if lone else gap, shape=shape, how=how, who=who)


def draw(style):
    """46 homes, one for each age gap from 0 to 45."""
    if style.startswith("mixed"):
        r = random.Random(977 + int(style[5:]))
        return [one(r, h, h, r.choice(SHAPES), r.choice([s for s in STYLES if s != "eldclaimant"])) for h in range(46)]
    n = STYLES.index(style)
    r = random.Random(52700 + n)
    return [one(r, h, h, SHAPES[(h * 3 + n) % len(SHAPES)], style) for h in range(46)]


def entries(t):
    """What is entered about each member's place in the family."""
    who, how = t["who"], t["how"]
    out = [{} for _ in who]
    pair = [i for i, w in enumerate(who) if w[2]]
    if how in ("headonly", "roles+head"):
        out[0]["is_benunit_head"] = True
    if how == "headall":
        for i, o in enumerate(out):
            o["is_benunit_head"] = i == 0
    if how == "headyounger":
        out[pair[-1]]["is_benunit_head"] = True
    if how == "oldesthead":
        out[max(range(len(who)), key=lambda i: who[i][1])]["is_benunit_head"] = True
    if how == "eldparent":
        out[0]["is_parent"] = True
    if how == "youngparent":
        out[pair[-1]]["is_parent"] = True
    if how == "bothparents":
        for i in pair:
            out[i]["is_parent"] = True
    if how == "parentsall":
        for i, o in enumerate(out):
            o["is_parent"] = i in pair
    if how in ("roles", "roles+head"):
        for i, o in enumerate(out):
            o["is_claimant_or_partner"] = i in pair
    if how == "rolestrue":
        for i in pair:
            out[i]["is_claimant_or_partner"] = True
    if how == "allfalse":
        for o in out:
            o["is_claimant_or_partner"] = False
    if how == "eldclaimant":
        out[0]["is_claimant_or_partner"] = True
    if how == "childflags":
        for i, o in enumerate(out):
            o["is_hbai_dependent_child"] = bool(who[i][5])
    if how == "married":
        for i, o in enumerate(out):
            o["marital_status"] = "MARRIED" if i in pair and len(pair) == 2 else "SINGLE"
    return out


def situation(homes, years, extra=None):
    P, B, H = {}, {}, {}
    for t in homes:
        names = []
        for w, e in zip(t["who"], entries(t)):
            d = {"age": w[1], "employment_income": w[3], "savings_interest_income": w[4], "is_in_non_advanced_education": bool(w[6]), **e, **t.get("person", {})}
            name = f"{w[0]}_{t['h']}"
            P[name] = {k: {y: v for y in years} for k, v in d.items()}
            names.append(name)
        u = {"would_claim_child_benefit": True, "child_benefit_opts_out": False, "would_claim_uc": False, **t.get("unit", {})}
        if t["how"] == "married":
            u["is_married"] = sum(w[2] for w in t["who"]) == 2
        B[f"u{t['h']}"] = {"members": names, **{k: {y: v for y in years} for k, v in u.items()}}
        H[f"h{t['h']}"] = {"members": list(names), "region": {y: t.get("region", "NORTH_WEST") for y in years}}
    return {"people": P, "benunits": B, "households": H}


def limits(y):
    return (50000, 60000) if y < 2024 else (60000, 80000)


def charge(income, cb, y):
    """One percentage point for each full hundredth of the band, on whole pounds."""
    lo, hi = limits(y)
    points = min(100, max(0, (income - lo) * 100 // (hi - lo)))
    return points * int(cb + 0.001) // 100


def counted(t):
    """Everyone the joint charge counts: the claimant and partner where they are
    entered, and otherwise everyone who isn't a dependent child."""
    who = t["who"]
    if t["how"] in ("roles", "rolestrue", "roles+head", "eldclaimant"):
        return [i for i, w in enumerate(who) if w[2]]
    return [i for i, w in enumerate(who) if not w[5]]


# Income split -------------------------------------------------------------
SPLIT = ["none", "headonly", "bothparents", "status", "statusonly", "marriedonly", "roles", "rolesmarried", "notmarried", "mix1", "mix2"]


def split_homes(style):
    r = random.Random(61000 + SPLIT.index(style))
    out = []
    for h in range(46):
        how = r.choice(SPLIT[:9]) if style.startswith("mix") else style
        shape = ["pair", "pair", "childless", "grand", "grown"][(h + SPLIT.index(style)) % 5]
        b = r.randint(38, 45) if shape == "grown" else r.randint(20, 45)
        a = b + h
        x, y = r.choice([0, 6000, 12000, 13000, 20000, 30000, 45000, 52000]), r.choice([10000, 16000, 28000, 50000, 58000, 64000, 78000, 90000, 110000, 124000, 160000, 210000])
        if r.random() < 0.5:
            x, y = y, x
        who = [("a", a, 1, x, 0, 0, 0), ("b", b, 1, y, 0, 0, 0)]
        if shape == "grand":
            who.append(("g", a + 25, 0, 9000, 0, 0, 0))
        if shape == "grown":
            who.append(("s", r.randint(20, 22), 0, 24000, 0, 0, 0))
        if shape != "childless":
            who.append(("k", r.randint(0, min(15, b - 16)), 0, 0, 0, 1, 0))
        base = {"headonly": "headonly", "bothparents": "bothparents", "roles": "roles", "rolesmarried": "roles", "status": "married"}.get(how, "none")
        t = dict(h=h, gap=h, shape=shape, how=base, style=how, who=who, person={"would_claim_marriage_allowance": True}, unit={})
        if how in ("marriedonly", "rolesmarried"):
            t["unit"] = {"is_married": True}
        if how == "notmarried":
            t["unit"] = {"is_married": False}
        if how == "statusonly":
            t["status"] = True
        out.append(t)
    return out


def split_situation(homes, years):
    s = situation(homes, years)
    for t in homes:
        if t.get("status"):
            for w in t["who"]:
                s["people"][f"{w[0]}_{t['h']}"]["marital_status"] = {y: "MARRIED" if w[2] else "SINGLE" for y in years}
    return s


def tax(income, y):
    """England, pay only: allowance £12,570 less £1 for each £2 over £100,000."""
    pa = max(0, 12570 - max(0, income - 100000) / 2)
    left, top = max(0, income - pa), 150000 if y < 2023 else 125140
    return 0.2 * min(left, 37700) + 0.4 * max(0, min(left, top) - 37700) + 0.45 * max(0, left - top)


def rule_tax(t, y, cb):
    """The couple's Income Tax with the charge: apart, split, and by the rule."""
    x, z = sorted(w[3] for w in t["who"] if w[2])
    married = t["style"] != "notmarried"
    apart = tax(x, y) + tax(z, y)
    if married and z <= 50270:
        gain = min(252, tax(z, y)) - 0.2 * max(0, min(1260, x - 11310))
        apart -= max(0, gain)
    apart += charge(z, cb, y)
    half = (x + z) / 2
    split = 2 * tax(half, y) + charge(half, cb, y)
    return apart, split, min(apart, split) if married else apart


CB = "gov.contrib.conservatives.cb_hitc_household"
CPS = "gov.contrib.cps.marriage_tax_reforms."
IT = CPS + "marriage_neutral_it.neutralise_income_tax"
MA = CPS + "expanded_ma.remove_income_condition"
SCP = "gov.contrib.scotland.scottish_child_payment.in_effect"
ALL = "2015-01-01.2045-12-31"
MAIN = "f21841d5ee551b26a353f6d9b7656d4ded6f8cba"


def build(s, reform=None):
    from policyengine_uk import Simulation

    return Simulation(situation=copy.deepcopy(s), reform=reform)


def job_cb(style):
    homes = draw(style)
    sim = build(situation(homes, YEARS), {CB: {ALL: True}})
    entered = np.array([w[3] + w[4] for t in homes for w in t["who"]], float)
    out = {}
    for y in YEARS:
        off = np.flatnonzero(np.abs(np.asarray(sim.calculate("adjusted_net_income", y)) - entered) > 0.01)
        paid = np.asarray(sim.calculate("CB_HITC", y)).astype(float).round(2)
        out[y] = [[[int(i), float(paid[i])] for i in np.flatnonzero(paid)], np.asarray(sim.calculate("child_benefit", y)).astype(float).round(2).tolist(), off.tolist()]
    return out


def job_it(style):
    s = split_situation(split_homes(style), [2022, 2026])
    sim = build(s, {IT: {ALL: True}})
    return {y: [np.asarray(sim.calculate(v, y)).astype(float).round(2).tolist() for v in ("income_tax", "child_benefit", "adjusted_net_income", "CB_HITC")] for y in (2022, 2026)}


def law_homes(style):
    t = draw(style)
    for i, x in enumerate(t):
        x["region"] = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"][i % 5]
        x["unit"] = {"would_claim_uc": i % 2 == 0}
        x["person"] = {"would_claim_scp": True, "would_claim_marriage_allowance": True}
    return t


FOUR = {CB: {"2026": True}, IT: {"2026": True}, MA: {"2026": True}, SCP: {"2026": True}}


def digest(x):
    x = np.asarray(x)
    if x.dtype.kind == "O":
        x = x.astype(str)
    return hashlib.sha1(str(x.dtype).encode() + x.tobytes()).hexdigest()[:12]


def job_law(style, everything):
    years = [2026, 2028] if everything else [2016, 2022, 2025, 2026, 2027, 2028]
    s = situation(law_homes(style), years)
    out = {}
    for name, reform in (("law", None), ("dated", FOUR)):
        sim = build(s, reform)
        names = sorted(sim.tax_benefit_system.variables) if everything else """CB_HITC income_tax marriage_allowance net_income adjusted_net_income
scottish_child_payment child_benefit household_net_income universal_credit pension_credit gov_balance winter_fuel_allowance national_insurance
household_benefits household_tax hbai_household_net_income benefits_premiums child_tax_credit working_tax_credit housing_benefit council_tax_benefit
is_claimant_or_partner is_hbai_dependent_child is_married income_support tax_credits personal_allowance taxable_income earned_income poverty_line in_poverty""".split()
        for y in years:
            for v in names:
                if v not in sim.tax_benefit_system.variables:
                    continue
                try:
                    out[name, v, y] = digest(sim.calculate(v, y))
                except Exception as error:
                    out[name, v, y] = "ERR" + type(error).__name__
    return out


def example_homes():
    kids = lambda n, first=0: [(f"k{i}", 5 + i, 0, 0, first if i == 0 else 0, 1, 0) for i in range(n)]
    H = []
    def add(how, *who):
        H.append(dict(h=len(H), gap=0, shape="", how=how, who=list(who)))
    add("headonly", ("a", 65, 1, 30000, 0, 0, 0), ("b", 35, 1, 70000, 0, 0, 0), *kids(3))
    add("none", ("a", 20, 1, 70000, 0, 0, 0), ("b", 17, 1, 20000, 0, 0, 0), *kids(1))
    add("eldparent", ("a", 49, 1, 45000, 0, 0, 0), ("b", 23, 1, 70000, 0, 0, 0), *kids(1))
    for n in range(1, 7):
        add("none", ("a", 40, 1, 30000, 0, 0, 0), ("b", 38, 1, 20000, 0, 0, 0), *kids(n, 45000))
    add("none", ("a", 20, 1, 50000, 0, 0, 0), ("b", 17, 1, 30000, 0, 0, 0), ("g", 60, 0, 0, 0, 0, 0), *kids(1))
    add("none", ("a", 36, 1, 50000, 0, 0, 0), ("b", 17, 1, 30000, 0, 0, 0), *kids(1))
    add("roles", ("a", 48, 1, 30000, 0, 0, 0), ("b", 46, 1, 20000, 0, 0, 0), ("s", 19, 0, 40000, 0, 0, 0), *kids(4))
    return H


def job_ex():
    s = situation(example_homes(), YEARS)
    sim = build(s, {CB: {ALL: True}})
    return {y: [np.asarray(sim.calculate(v, y)).astype(float).round(2).tolist() for v in ("CB_HITC", "child_benefit")] for y in YEARS}


JOBS = {"ex": (job_ex, ())}
for st in STYLES + ["mixed1", "mixed2", "mixed3", "mixed4"]:
    JOBS[f"cb-{st}"] = (job_cb, (st,))
for st in SPLIT:
    JOBS[f"it-{st}"] = (job_it, (st,))
for st in ("mixed5", "mixed6", "none", "roles", "headall", "married", "bothparents"):
    JOBS[f"law-{st}"] = (job_law, (st, False))
JOBS["lawall-mixed7"] = (job_law, ("mixed7", True))
JOBS["lawall-none"] = (job_law, ("none", True))
ALL_JOBS = list(JOBS)
JOBS = {k: v for k, v in JOBS.items() if ONLY(k)}


def main_tree():
    root = "/tmp/yy-main"
    with open("/tmp/yy-main.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not os.path.exists(root + "/done"):
            subprocess.run(["git", "fetch", "--quiet", "--depth=1", "https://github.com/PolicyEngine/policyengine-uk", MAIN], check=True)
            os.makedirs(root)
            tar = subprocess.run(["git", "archive", MAIN], check=True, capture_output=True).stdout
            subprocess.run(["tar", "x", "-C", root], input=tar, check=True)
            open(root + "/done", "w").close()
    return root


def side(job, root):
    out = f"/tmp/yy-{job}-{os.path.basename(root)}.pickle"
    done = subprocess.run([sys.executable, os.path.abspath(__file__), job, out, root], cwd=root, env=dict(os.environ, PYTHONPATH=root), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    with open(out, "rb") as f:
        found = pickle.load(f)
    assert found["file"].startswith(root + "/"), found["file"]
    return found["result"]


def compare(job):
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(lambda root: side(job, root), (main_tree(), here))
    if not job.startswith("law"):
        return dict(job=job, r={y: [[m] if m == j else [m, j] for m, j in zip(old[y], new[y])] for y in old})
    shared = [k for k in new if k in old]
    dated = lambda k: k[0] == "dated"
    return dict(
        job=job,
        amounts=len(shared),
        only_one_side=sorted({k[1] for k in set(old) ^ set(new)})[:30],
        errors=[sum(str(x).startswith("ERR") for x in side_.values()) for side_ in (old, new)],
        law_differs=[k for k in shared if not dated(k) and old[k] != new[k]],
        dated_vs_law_outside=[k for k in shared if dated(k) and k[2] != 2026 and new[k] != new[("law", *k[1:])]],
        dated_inside_moves=sum(dated(k) and k[2] == 2026 and new[k] != new[("law", *k[1:])] for k in shared),
    )


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore")
    sys.path[:] = [sys.argv[3]] + [p for p in sys.path if not p.endswith("policyengine_uk/tests")]
    import policyengine_uk

    fn, args = JOBS[sys.argv[1]]
    result = fn(*args)
    with open(sys.argv[2], "wb") as f:
        pickle.dump({"result": result, "file": policyengine_uk.__file__}, f)
else:
    import base64
    import json
    import lzma

    import pytest

    @pytest.mark.parametrize("job", list(JOBS))
    def test_job(job):
        packed = base64.b85encode(lzma.compress(json.dumps(compare(job), separators=(",", ":")).encode())).decode()
        tag = ALL_JOBS.index(job)
        pytest.fail("\n".join(f"Z{tag:02d}{k:02d}:" + packed[380 * k : 380 * k + 380] for k in range(len(packed) // 380 + 1)), pytrace=False)
