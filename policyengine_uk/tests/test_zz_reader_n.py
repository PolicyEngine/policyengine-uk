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
    trees = {"fix": root}
    for label, sha in (("main", MAIN), ("head", before)):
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


BEFORE = "36925158fc319b5a6658756f8040d60796e6b7da"
T, P, E, R, B = "self_employment_income", "private_pension_income", "employment_income", "property_income", "blind_persons_allowance"
HBI, PCI, CTI = "housing_benefit_applicable_income", "pension_credit_income", "council_tax_reduction_applicable_income"
EL = "makes_marriage_allowance_election"
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OUT = [HBI, PCI, CTI, "housing_benefit", "pension_credit", "guarantee_credit", "savings_credit", "council_tax_reduction", "income_support", "universal_credit", "household_net_income", "income_tax", "personal_allowance", EL]
AWARD = ["housing_benefit", "pension_credit", "council_tax_reduction", "household_net_income"]


def home(nation, *people, rent=14_000, tax=1_200, fams=None):
    fams = fams or [[dict(is_claimant_or_partner=True, would_claim_marriage_allowance=True, **p) for p in people]]
    fams[0][0].update(housing_benefit_reported=1, council_tax_benefit_reported=1)
    return dict(fams=fams, house=dict(country=nation, tenure_type="RENT_FROM_COUNCIL", rent=rent, council_tax=tax))


def bands(x):
    return 0.2 * min(max(0, x), 31_785) + 0.4 * min(max(0, x - 31_785), 118_215) + 0.45 * max(0, x - 150_000)


def allowance(p):
    """Section 35 or 37 allowance before a transfer, without the blind one."""
    total = sum(p.get(k, 0) for k in (T, P, E, R))
    pa = 10_600 - int(max(0, total - 100_000) / 2)
    if p["age"] >= 78:
        pa = max(pa, 10_660 - 0.5 * max(0, total - 27_700))
    return max(0, pa)


def due(p, gives, gets, x):
    pa = allowance(p) - 1_060 * gives + p.get(B, 0)
    return max(0, bands(x - max(0, pa)) - 212 * gets)


def total_tax(fam, elect):
    return sum(due(p, elect[j], len(fam) == 2 and elect[1 - j], sum(p.get(k, 0) for k in (T, P, E, R))) for j, p in enumerate(fam))


def least(fam):
    options = [total_tax(fam, [0] * len(fam))]
    if len(fam) == 2:
        for g in (0, 1):
            giver, other = fam[g], fam[1 - g]
            inc = lambda p: sum(p.get(k, 0) for k in (T, P, E, R)) - allowance(p) - p.get(B, 0)
            if inc(giver) <= 31_785 - 1_060 and inc(other) <= 31_785:
                options.append(total_tax(fam, [g == 0, g == 1]))
    return min(options)


def law(fam, elect):
    """Assessed income: Pension Credit and Housing Benefit; Council Tax Reduction."""
    gross = pc = ct = earn = 0
    for j, p in enumerate(fam):
        g, r = elect[j], len(fam) == 2 and elect[1 - j]
        t, pen, w, rent = (p.get(k, 0) for k in (T, P, E, R))
        f = lambda x: due(p, g, r, x)
        other = f(rent + pen) - f(rent)
        pay = f(rent + pen + t + w) - f(rent + pen + t)
        pc += 0.2 * max(0, t - (10_600 - 1_060 * g))
        ct += 0.2 * max(0, t - max(0, allowance(p) - 1_060 * g))
        gross += t + pen + w - other - pay
        earn += t + w
    out = min(earn, 260 * len(fam))
    return gross - pc - out, gross - ct - out


def older(n=1_500, seed=1938):
    r = Random(seed)
    homes = []

    def person(age, kinds):
        p = {"age": age}
        for k in kinds:
            p[k] = r.choice([r.randint(1, 30_000), r.randint(8_000, 13_000), r.randint(8_000, 13_000), 9_540, 10_600, 10_660])
        if r.random() < 0.06:
            p[B] = 2_290
        return p

    kinds = [[T], [T], [P], [T, P], [T, E], [E], [R], [T, E, P], [E, P], [T, R], []]
    for k in range(n):
        a = person(r.randint(78, 92), r.choice(kinds))
        fam = [a]
        if r.random() < 0.65:
            fam.append(person(r.choice([r.randint(66, 77), r.randint(66, 90)]), r.choice(kinds)))
            if r.random() < 0.5:
                fam.reverse()
        homes.append(home(NATIONS[k % 4], *fam, rent=r.choice([5_000, 10_000, 14_000, 20_000]), tax=r.choice([1_200, 4_500])))
    return homes


def ranges():
    """One amount at a time over its full range, for older traders."""
    homes = []
    steps = [0, 1, 5_000, 9_539, 9_540, 9_541, 9_600, 9_601, 10_599, 10_600, 10_601, 10_630, 10_659, 10_660, 10_661, 11_720, 12_000, 13_000, 15_000, 16_660, 17_099, 17_100, 17_101, 17_159, 17_160, 17_161, 17_219, 17_220, 17_221, 17_222, 20_000, 27_699, 27_700, 27_701, 27_819, 27_820, 27_821, 30_000, 42_385, 42_386, 45_000, 60_000, 100_000, 101_000, 121_200, 160_000]
    for x in steps:
        homes += [
            home("ENGLAND", {"age": 81, T: x}),
            home("WALES", {"age": 81, T: x, P: 10_600}),
            home("ENGLAND", {"age": 81, T: x, E: 3_000}),
            home("SCOTLAND", {"age": 81, T: 10_600, P: x}),
            home("ENGLAND", {"age": 81, T: 10_600, E: x}),
            home("ENGLAND", {"age": 81, T: x}, {"age": 72, P: 15_000}),
            home("ENGLAND", {"age": 81, P: 9_000}, {"age": 80, T: x}),
            home("WALES", {"age": 81, T: 10_000}, {"age": 72, P: x}),
            home("SCOTLAND", {"age": 81, T: 10_000}, {"age": 72, T: x}),
            home("ENGLAND", {"age": 81, T: 10_000, E: 500}, {"age": 72, T: 12_000, E: x}),
            home("ENGLAND", {"age": 81}, {"age": 72, T: x, E: 3_000}),
            home("NORTHERN_IRELAND", {"age": 79, R: x}, {"age": 80, T: 12_000}, rent=6_000),
            home("WALES", {"age": 77, P: x}, {"age": 80, T: 12_000}),
            home("ENGLAND", {"age": 77, P: 9_000}, {"age": 80, T: x, P: 6_000}),
        ]
    return homes


def mixed(n=300, seed=77):
    """Homes of every kind, for the comparison of the commits only."""
    r = Random(seed)
    homes = []

    def adult(age):
        p = dict(age=age, is_claimant_or_partner=True, would_claim_marriage_allowance=r.random() < 0.8)
        for k, chance, low, high in ((P, 0.5 if age > 60 else 0, 0, 30_000), (T, 0.45, -4_000, 30_000), (E, 0.3, 0, 40_000), (R, 0.15, 0, 15_000), ("savings_interest_income", 0.2, 0, 8_000), ("dividend_income", 0.15, 0, 9_000), ("state_pension_reported", 0.4 if age > 65 else 0, 0, 9_000)):
            if r.random() < chance:
                p[k] = r.randint(low, high)
        if r.random() < 0.05:
            p[B] = 2_290
        return p

    for k in range(n):
        fams = [[adult(r.choice([r.randint(76, 92), r.randint(76, 92), r.randint(18, 77)]))]]
        if r.random() < 0.6:
            fams[0].append(adult(r.choice([r.randint(66, 90), r.randint(30, 80)])))
        if r.random() < 0.15:
            fams[0].append({"age": r.randint(1, 15)})
        if r.random() < 0.2:
            fams.append([adult(r.randint(18, 88))])
        homes.append(home(r.choice(NATIONS), fams=fams, rent=r.choice([5_000, 14_000]), tax=r.choice([0, 1_500, 4_500])))
    return homes


O = "ENGLAND"
NAMED = {
    "81 pension 15,000 + 70 profit 12,000": home(O, {"age": 81, P: 15_000}, {"age": 70, T: 12_000}, tax=4_500),
    "same, Wales": home("WALES", {"age": 81, P: 15_000}, {"age": 70, T: 12_000}, tax=4_500),
    "same, Scotland": home("SCOTLAND", {"age": 81, P: 15_000}, {"age": 70, T: 12_000}, tax=4_500),
    "same, both 77 and 70": home(O, {"age": 77, P: 15_000}, {"age": 70, T: 12_000}, tax=4_500),
    "81 pension 12,500 + 70 profit 500 rent 13,000": home(O, {"age": 81, P: 12_500}, {"age": 70, T: 500, R: 13_000}, rent=6_000, tax=4_500),
    "81 profit 12,000 pension 15,000 + 80 profit 12,000": home(O, {"age": 81, P: 15_000, T: 12_000}, {"age": 80, T: 12_000}, tax=4_500, rent=20_000),
    "85 profit 11,000 + 66 blind profit 11,000 rent 12,000": home(O, {"age": 85, T: 11_000}, {"age": 66, T: 11_000, R: 12_000, B: 2_290}, tax=4_500),
    "81 profit 12,000 pension 15,800": home(O, {"age": 81, T: 12_000, P: 15_800}, tax=4_500, rent=20_000),
    "79 profit 1,000 pension 12,000 + 77 blind profit 18,000": home(O, {"age": 79, P: 12_000, T: 1_000}, {"age": 77, T: 18_000, B: 2_290}, tax=4_500, rent=20_000),
    "79 profit 1,000 pension 12,000 + 77 profit 18,000": home(O, {"age": 79, P: 12_000, T: 1_000}, {"age": 77, T: 18_000}, tax=4_500, rent=20_000),
    "83 profit 200 pension 27,600": home(O, {"age": 83, T: 200, P: 27_600}, tax=4_500, rent=20_000),
    "81 profit 12,000 pension 15,760": home(O, {"age": 81, T: 12_000, P: 15_760}, tax=4_500, rent=20_000),
}


def moves(old, new, homes, names):
    who, out = {}, {}
    own = [(i, f) for i, h in enumerate(homes) for f, fam in enumerate(h["fams"]) for _ in fam]
    fown = [(i, f) for i, h in enumerate(homes) for f in range(len(h["fams"]))]
    for name in names:
        a, b = old[name], new[name]
        if a is None or b is None:
            out[name] = "absent"
            continue
        m = [(round(y - x, 2), k) for k, (x, y) in enumerate(zip(a, b)) if abs(y - x) > 0.03]
        if m:
            out[name] = (sum(g < 0 for g, _ in m), sum(g > 0 for g, _ in m), min(m)[0], max(m)[0])
            for g, k in m:
                i = own[k][0] if len(b) == len(own) != len(fown) else fown[k][0] if len(b) == len(fown) != len(homes) else k
                who.setdefault(i, {})[name[:14]] = g
    return who, out


def show(h):
    short = {T: "T", P: "P", E: "E", R: "R", B: "B", "age": "", "savings_interest_income": "I", "dividend_income": "D", "state_pension_reported": "SP"}
    return h["house"]["country"][:3] + " " + " + ".join(" ".join(f"{short[k]}{v}" for k, v in p.items() if k in short) for f in h["fams"] for p in f)


def pairs(n=900, seed=6):
    """One partner of 78 or more, the other trades."""
    r = Random(seed)
    homes = []
    for k in range(n):
        a, b = {"age": r.randint(78, 92)}, {"age": r.randint(66, 77)}
        a[P] = r.randint(9_000, 30_000)
        b[T] = r.randint(1, 20_000)
        if r.random() < 0.3:
            b[R] = r.randint(1, 20_000)
        if r.random() < 0.2:
            b[P] = r.randint(1, 14_000)
        if r.random() < 0.2:
            a[T] = r.randint(1, 20_000)
        if r.random() < 0.15:
            r.choice([a, b])[B] = 2_290
        if r.random() < 0.15:
            r.choice([a, b])[E] = r.randint(1, 15_000)
        homes.append(home(NATIONS[k % 4], *r.choice([(a, b), (b, a)]), rent=r.choice([5_000, 14_000, 20_000]), tax=4_500))
    return homes


def band(n=300, seed=27):
    """Older traders with £27,700 to £27,820 of income, where the allowance shrinks."""
    r = Random(seed)
    homes = []
    for k in range(n):
        total = r.randint(27_690, 27_830)
        t = r.randint(1, 16_500)
        homes.append(home(NATIONS[k % 4], {"age": r.randint(78, 90), T: t, P: total - t}, rent=20_000, tax=4_500))
    return homes


def test_reader():
    import pytest

    sets = {"draw": older(n=1_000, seed=8), "ranges": ranges(), "pairs": pairs(), "band": band()}
    jobs = [[h, 2015, OUT] for h in sets.values()] + [[list(NAMED.values()), 2015, OUT], [mixed(), 2015, OUT], [mixed(), 2016, OUT]]
    got = on_commits(jobs, BEFORE)
    lines = ["TABLE"]
    for j, (label0, homes) in enumerate(sets.items()):
        per, stats, bad, awards = 0, {}, [], {}
        for i, h in enumerate(homes):
            fam = h["fams"][0]
            ids = range(per, per + len(fam))
            per += len(fam)
            elect = [bool(got["head"][j][EL][k]) for k in ids]
            right = law(fam, elect)
            for name, want in ((PCI, right[0]), (HBI, right[0]), (CTI, right[1])):
                if name == CTI and h["house"]["country"] == "NORTHERN_IRELAND":
                    continue
                gaps = {}
                for label in got:
                    v = got[label][j]
                    w = want
                    if name != PCI:
                        w = 0 if v["guarantee_credit"][i] > 0 else want + v["savings_credit"][i]
                    gaps[label] = abs(v[name][i] - max(0, w))
                s = stats.setdefault(name[:7], dict(n=0, head_further=0, fix_further=0, fix_off=0, head_off=0))
                s["n"] += 1
                s["head_off"] += gaps["head"] > 0.06
                s["fix_off"] += gaps["fix"] > 0.06
                s["fix_further"] += gaps["fix"] > gaps["main"] + 0.06
                if gaps["head"] > gaps["main"] + 0.06:
                    s["head_further"] += 1
                    money = {a[:7]: round(got["head"][j][a][i] - got["main"][j][a][i], 2) for a in AWARD}
                    bad.append((round(gaps["head"] - gaps["main"], 2), name[:5], show(h), int(any(elect)), "law", round(want, 2), "main", got["main"][j][name][i], "head", got["head"][j][name][i], "fix", got["fix"][j][name][i], money))
                if gaps["fix"] > gaps["main"] + 0.06:
                    awards[i] = (name[:5], show(h), round(gaps["fix"] - gaps["main"], 2))
        lines.append(f"~{label0}: {len(homes)} homes {stats}")
        older_trades = [x for x in bad if any(p.split(" ")[0].isdigit() and int(p.split(" ")[0]) >= 78 and " T" in p for p in x[2][4:].split(" + "))]
        lines.append(f"~  head further where the older one trades: {len(older_trades)}; largest gap {max([x[0] for x in bad], default=0)}")
        for x in sorted(bad, key=lambda x: -x[0])[:4] + sorted(bad, key=lambda x: -abs(x[-1]["housing"]) - abs(x[-1]["council"]) - abs(x[-1]["pension"]))[:4]:
            lines.append(f"~  {x}"[:395])
        lines.append(f"~  fix further: {list(awards.values())[:3]}")
    for j, (label0, homes) in enumerate(sets.items()):
        net = [(round(y - x, 2), show(h)) for x, y, h in zip(got["main"][j]["household_net_income"], got["head"][j]["household_net_income"], homes)]
        lines.append(f"~NET {label0} main to head: {sum(x[0] < -0.03 for x in net)} lose, {sum(x[0] > 0.03 for x in net)} gain, least {min(net)} most {max(net)}")
    k = 0
    for i, (name, h) in enumerate(NAMED.items()):
        el = got["head"][4][EL][k:k + len(h["fams"][0])]
        k += len(h["fams"][0])
        lines.append(f"~NAMED {name}: law {[round(x, 2) for x in law(h['fams'][0], el)]} elect {el} | " + " | ".join(label + " " + " ".join(f"{got[label][4][v][i]:.2f}" for v in (HBI, PCI, CTI, "pension_credit", "housing_benefit", "council_tax_reduction", "household_net_income")) for label in ("main", "head", "fix")))
    for j, homes in ((5, mixed()), (6, mixed())):
        w, o = moves(got["head"][j], got["fix"][j], homes, OUT)
        lines.append(f"~MOVE head to fix, mixed: {len(w)} {o}"[:395])
    pytest.fail("\n".join(lines), pytrace=False)


if __name__ == "__main__":
    work(*sys.argv[2:])
