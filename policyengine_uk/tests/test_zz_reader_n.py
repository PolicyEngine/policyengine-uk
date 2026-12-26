"""Throwaway comparison of made-up homes on three commits. Not for merging."""

import json
import os
import subprocess
import sys
from pathlib import Path
from random import Random

MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = [f"p{i}_{f}_{j}" for j in range(len(fam))]
            for n, p in zip(m, fam):
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            every += m
            adults = sum(p["age"] > 18 for p in fam)
            s["benunits"][f"b{i}_{f}"] = {"members": m, "is_married": {year: adults == 2}}
        s["households"][f"h{i}"] = {"members": every, **{k: {year: v} for k, v in h["house"].items()}}
    return s


def work(source, target):
    import policyengine_uk

    assert str(Path(policyengine_uk.__file__).parents[1]) == os.getcwd(), policyengine_uk.__file__
    from policyengine_uk import Simulation

    out = []
    for homes, year, names in json.loads(Path(source).read_text()):
        sim = Simulation(situation=build(homes, year))
        got = {}
        for name in names:
            if name not in sim.tax_benefit_system.variables:
                got[name] = None
                continue
            got[name] = [round(float(x), 2) for x in sim.calculate(name, year)]
        out.append(got)
    Path(target).write_text(json.dumps(out))


def on_commits(jobs, before):
    """The results of the jobs on main, before the repair and at the head."""
    here = Path(__file__).resolve()
    root = here.parents[2]
    tmp = root.parent / "zz_reader"
    tmp.mkdir(exist_ok=True)
    (tmp / "jobs.json").write_text(json.dumps(jobs))
    trees = {"head": root}
    for label, sha in (("main", MAIN), ("before", before)):
        subprocess.run(["git", "-C", str(root), "fetch", "-q", "--depth", "1", "origin", sha], check=True)
        trees[label] = tmp / label
        subprocess.run(["git", "-C", str(root), "worktree", "add", "-q", "--detach", str(trees[label]), sha], check=True)
    runs = {}
    for label, tree in trees.items():
        env = dict(os.environ, PYTHONPATH=str(tree), PYTHONWARNINGS="ignore")
        runs[label] = subprocess.Popen([sys.executable, str(here), "work", str(tmp / "jobs.json"), str(tmp / f"{label}.json")], cwd=tree, env=env, stdout=subprocess.DEVNULL, stderr=(tmp / f"{label}.err").open("w"))
    for label, p in runs.items():
        assert p.wait() == 0, label + (tmp / f"{label}.err").read_text()[-1500:]
    return {label: json.loads((tmp / f"{label}.json").read_text()) for label in runs}


BEFORE = "4d0d344f611dc675c82f2ce7c637b66c2d9d7bc8"
W, C, P, D, I = "employment_income", "employee_pension_contributions", "personal_pension_contributions", "dividend_income", "savings_interest_income"
U = "unused_pension_annual_allowance"
PAY = "low_earners_pension_payment"
UK = [(37_700, 0.2), (125_140, 0.4), (1e12, 0.45)]
SCOT = [(2_827, 0.19), (14_921, 0.2), (31_092, 0.21), (62_430, 0.42), (125_140, 0.45), (1e12, 0.48)]


def slices(bands, lo, hi):
    total, start = 0, 0
    for top, rate in bands:
        total += rate * max(0, min(hi, top) - max(lo, start))
        start = top
    return total


def tax(w, sav, div, net, ras, scot, extra=0, off=0, excess=0):
    """Income tax with the annual allowance charge. net: net pay relief; ras and
    extra: contributions that raise the limits; off: more taken off adjusted net income."""
    income = w + sav + div - net
    ani = income - ras - off
    pa = max(0, 12_570 - int(max(0, ani - 100_000) / 2))
    left = pa
    ns = max(0, w - net - left); left -= min(left, w - net)
    s = max(0, sav - left); left -= min(left, sav)
    d = max(0, div - left)
    taxable = ns + s + d

    up = ras + extra
    uk = [(t + up if t < 1e12 else t, r) for t, r in UK] if ns > 37_700 else UK
    if scot:
        nsb = [(t + up if 14_000 < t < 1e12 else t, r) for t, r in SCOT] if ns > 14_921 else SCOT
    else:
        nsb = uk
    t = slices(nsb, 0, ns)
    psa = 0 if taxable > uk[1][0] else 500 if taxable > uk[0][0] else 1_000
    zero = max(max(0, min(s, 5_000 - ns)), 0)
    zero = min(s, zero + psa)
    t += slices(uk, ns + zero, ns + s)
    dz = min(d, 500)
    divb = [(uk[0][0], 0.0875), (uk[1][0], 0.3375), (1e12, 0.3935)]
    t += slices(divb, ns + s + dz, ns + s + d)
    if excess:
        t += slices(nsb if scot else uk, taxable, taxable + excess)
    return t


def law(p, nation):
    w, c, r, d, i = (p.get(k, 0) for k in (W, C, P, D, I))
    scot = nation == "SCOTLAND"
    excess = max(0, c + r - 60_000 - p.get(U, 0))
    saved = tax(w, i, d, 0, r, scot, excess=excess) - tax(w, i, d, c, r, scot, excess=excess)
    hyp = 0.2 * c
    if nation in ("LONDON", "NORTHERN_IRELAND"):
        hyp += tax(w, i, d, 0, r, scot, off=c, excess=excess) - tax(w, i, d, 0, r, scot, extra=c, off=c, excess=excess)
    return max(0, hyp - max(0, saved))


NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def single(nation, **p):
    return dict(fams=[[dict(age=40, **p)]], house={"region": nation})


def sweep():
    homes = []
    edges = [99_999, 100_000, 100_001, 100_002, 112_570, 125_138, 125_139, 125_140, 125_141, 125_142]
    for nation in NATIONS:
        for w in edges:
            for c in (500, 5_000, w - 100_000, w - 50_270, w - 12_570, w):
                if c > 0:
                    homes.append(single(nation, **{W: w, C: c, U: 200_000}))
        for w in edges[1::3]:
            for r in (1, 2_000, 12_000, 30_000):
                for c in (w - 60_000, w - 12_570 - r, w - r):
                    homes.append(single(nation, **{W: w, C: c, P: r, U: 200_000}))
    r = Random(1226)
    for _ in range(1_600):
        nation = r.choice(NATIONS + ["LONDON", "NORTHERN_IRELAND"])
        w = r.choice([r.randint(90_000, 140_000), r.randint(95_000, 106_000), r.randint(120_000, 132_000), r.randint(5_000, 220_000)])
        c = r.choice([w, w - r.randint(0, 14_000), r.randint(1, w), r.randint(1, 3_000)])
        c = max(1, c)
        ras = r.choice([0, 0, r.randint(1, 20_000), 100]) if w - c > 0 else 0
        p = {W: w, C: c, P: min(ras, w - c), U: r.choice([200_000, 200_000, 0]) if w <= 180_000 else 200_000}
        if r.random() < 0.25:
            p[D] = r.randint(1, 50_000)
        if r.random() < 0.2:
            p[I] = r.randint(1, 20_000)
        homes.append(single(nation, **p))
    return homes


def drawn(n=300, seed=3372):
    r = Random(seed)
    homes = []

    def adult(age):
        q = dict(age=age, would_claim_marriage_allowance=r.random() < 0.7)
        if r.random() < 0.8:
            q[W] = r.choice([r.randint(0, 60_000), r.randint(80_000, 150_000), 12_570, 100_000, 125_140, 50_270])
            q[C] = r.choice([0, 600, -200, q[W], r.randint(0, q[W]), r.randint(0, 40_000)])
            q[P] = r.choice([0, 0, 0, 1_200, r.randint(0, 20_000)])
            q[U] = r.choice([0, 0, 150_000])
        if r.random() < 0.2:
            q["self_employment_income"] = r.choice([-5_000, r.randint(0, 40_000)])
        if age > 65:
            q["private_pension_income"] = r.randint(0, 40_000)
        for k in (D, I, "property_income", "gift_aid"):
            if r.random() < 0.15:
                q[k] = r.randint(1, 30_000)
        return q

    for k in range(n):
        old = r.random() < 0.15
        fam = [adult(r.randint(67, 80) if old else r.randint(20, 64))]
        if r.random() < 0.55:
            fam.append(adult(r.randint(20, 80)))
        fam += [dict(age=r.randint(0, 15)) for _ in range(r.choice([0, 0, 1, 2]))]
        fams = [fam]
        if r.random() < 0.2:
            fams.append([adult(r.randint(20, 80))])
        homes.append(dict(fams=fams, house={"region": r.choice(NATIONS), "rent": 9_000, "council_tax": 1_500}))
    return homes


OUT = [PAY, "household_net_income", "household_benefits", "gov_spending", "household_tax", "income_tax", "national_insurance", "universal_credit", "pension_credit", "housing_benefit", "child_benefit", "council_tax_benefit", "personal_pension_contributions_tax", "CB_HITC", "hbai_household_net_income"]
NAMED = [
    ("12,000/600", 120, single("LONDON", **{W: 12_000, C: 600})),
    ("13,000/600", 34, single("LONDON", **{W: 13_000, C: 600})),
    ("30,000/600", 0, single("LONDON", **{W: 30_000, C: 600})),
    ("60,000/50,000", 514, single("LONDON", **{W: 60_000, C: 50_000})),
    ("60,000/50,000 Wales", 0, single("WALES", **{W: 60_000, C: 50_000})),
    ("110,000/100,000+10,000 ras", 2_974, single("LONDON", **{W: 110_000, C: 100_000, P: 10_000})),
    ("120,000 all, 60,000 unused", 0, single("LONDON", **{W: 120_000, C: 120_000, U: 60_000})),
    ("110,000 all, 60,000 unused", 514, single("LONDON", **{W: 110_000, C: 110_000, U: 60_000})),
    ("110,000/105,000", 0, single("LONDON", **{W: 110_000, C: 105_000, U: 60_000})),
    ("115,000 all", 0, single("LONDON", **{W: 115_000, C: 115_000, U: 60_000})),
    ("60,000 all + 45,000 dividends", 414.12, single("LONDON", **{W: 60_000, C: 60_000, D: 45_000})),
    ("NI 111,974 all, two children", 82.85, dict(fams=[[{"age": 40, W: 111_974, C: 111_974}, {"age": 5}, {"age": 3}]], house={"region": "NORTHERN_IRELAND"})),
    ("50,270/49,275 + 8,000 interest", 0, single("LONDON", **{W: 50_270, C: 49_275, I: 8_000})),
    ("60,000/50,000 spouse 30,000", 514, dict(fams=[[{"age": 40, W: 60_000, C: 50_000, "would_claim_marriage_allowance": True}, {"age": 40, W: 30_000, "would_claim_marriage_allowance": True}]], house={"region": "LONDON"})),
    ("20,000/5,000 other credit 1,486", 1_000, single("LONDON", **{W: 20_000, C: 5_000, "other_tax_credits": 1_486})),
]


MORE = [
    ("60,000/50,000 spouse 30,000 in one home", 514, dict(fams=[[{"age": 40, W: 60_000, C: 50_000}, {"age": 40, W: 30_000}]], house={"region": "LONDON"})),
    ("110,000/100,000 spouse 30,000", None, dict(fams=[[{"age": 40, W: 110_000, C: 100_000, U: 60_000}, {"age": 40, W: 30_000}]], house={"region": "LONDON"})),
    ("12,000/600 meant for relief at source", 120, single("LONDON", **{W: 12_000, C: 600})),
    ("12,000, 600 as personal contribution", 0, single("LONDON", **{W: 12_000, P: 600})),
    ("19%: Scotland 14,000/600", 6, single("SCOTLAND", **{W: 14_000, C: 600})),
]
LOCAL_A = [single("LONDON", **{W: 13_000, C: 600})]
LOCAL_B = LOCAL_A + [single("LONDON", **{W: 13_000, C: 600, "adjusted_net_income": 12_400})]


def children():
    r = Random(60)
    homes = []
    for _ in range(500):
        w = r.choice([r.randint(60_000, 150_000), r.randint(99_000, 126_000)])
        c = r.choice([w, w - r.randint(0, 50_000), r.randint(1, w)])
        fam = [{"age": 40, W: w, C: c, U: 200_000}] + [{"age": r.randint(1, 15)} for _ in range(r.randint(1, 3))]
        homes.append(dict(fams=[fam], house={"region": r.choice(NATIONS)}))
    return homes


def charge(ani, benefit):
    return int(min(100, max(0, int((ani - 60_000) / 200))) * int(benefit) / 100 + 1e-9)


def test_reader():
    import pytest

    named = NAMED + MORE
    kids = children()
    got = on_commits([[[h for _, _, h in named], 2025, [PAY]], [kids, 2025, [PAY, "child_benefit", "CB_HITC"]], [LOCAL_A, 2025, [PAY]], [LOCAL_B, 2025, [PAY, "adjusted_net_income"]]], BEFORE)
    lines = ["TABLE"]
    k = 0
    for name, want, h in named:
        lines.append(f"~NAMED {name}: said {want} before {got['before'][0][PAY][k]} head {got['head'][0][PAY][k]}")
        k += sum(len(f) for f in h["fams"])
    for label in ("before", "head"):
        k = 0
        off, further, paid = [], 0, 0
        for i, h in enumerate(kids):
            p, nation = h["fams"][0][0], h["house"]["region"]
            v = got[label][1][PAY][k]
            k += len(h["fams"][0])
            scot = nation == "SCOTLAND"
            cb = got[label][1]["child_benefit"][i]
            saved = tax(p[W], 0, 0, 0, 0, scot) - tax(p[W], 0, 0, p[C], 0, scot) + charge(p[W], cb) - charge(p[W] - p[C], cb)
            hyp = 0.2 * p[C]
            if nation in ("LONDON", "NORTHERN_IRELAND"):
                hyp += tax(p[W], 0, 0, 0, 0, scot, off=p[C]) - tax(p[W], 0, 0, 0, 0, scot, extra=p[C], off=p[C])
            right = max(0, hyp - saved)
            paid += v > 0
            if abs(v - right) > 0.03:
                off.append((round(v - right, 2), nation[:3], p[W], p[C], len(h["fams"][0]) - 1, v, round(right, 2)))
                further += abs(v - right) > right + 0.03
        off.sort(key=lambda x: -abs(x[0]))
        lines.append(f"~CHILDREN {label}: 500 parents, {paid} paid, {len(off)} off the hand sum, {further} further than main {off[:4]}")
    lines.append(f"~LOCAL {got['before'][2]} {got['before'][3]} head {got['head'][2]} {got['head'][3]}")
    root = Path(__file__).resolve().parents[2]
    for label in ("main", "before"):
        tree = root.parent / "zz_reader" / label
        for f in ("test_low_earners_pension_payment.py",):
            (tree / "policyengine_uk/tests" / f).write_text((root / "policyengine_uk/tests" / f).read_text())
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", f"policyengine_uk/tests/{f}"], cwd=tree, env=dict(os.environ, PYTHONPATH=str(tree)), capture_output=True, text=True)
            lines.append(f"~HEAD'S TESTS ON {label}: {r.stdout.strip().splitlines()[-1]}; " + " ".join(x.split("::")[1].split(" ")[0] for x in r.stdout.splitlines() if x.startswith("FAILED"))[:300])
    pytest.fail("\n".join(lines), pytrace=False)


if __name__ == "__main__":
    work(*sys.argv[2:])
