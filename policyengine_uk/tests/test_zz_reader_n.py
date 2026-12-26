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


BEFORE = "555b352a45428a2a7f0e49b683fde2e8ba9b7af5"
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
    "81 pension 10,660": home(O, {"age": 81, P: 10_660}),
    "blind 81 profit 11,000": home(O, {"age": 81, T: 11_000, B: 2_290}),
    "81 profit 12,000 pension 15,000 rent 20,000": home(O, {"age": 81, T: 12_000, P: 15_000}, rent=20_000, tax=0),
    "PC couple 81 rent 10,600, 80 profit 12,000": home(O, {"age": 81, R: 10_600}, {"age": 80, T: 12_000}, tax=0),
    "HB couple 81 pension 10,600, 80 profit 12,000": home(O, {"age": 81, P: 10_600}, {"age": 80, T: 12_000}, rent=10_000, tax=0),
    "79 + 72 profit 10,660 pay 3,000": home(O, {"age": 79}, {"age": 72, T: 10_660, E: 3_000}, rent=6_000, tax=4_500),
    "79 profit 9,000 pay 3,000": home(O, {"age": 79, T: 9_000, E: 3_000}, rent=6_000, tax=4_500),
    "81 profit 10,000 + 72 pension 15,000": home(O, {"age": 81, T: 10_000}, {"age": 72, P: 15_000}, tax=0),
    "81 profit 10,000 + 72 rent 20,000": home(O, {"age": 81, T: 10_000}, {"age": 72, R: 20_000}, rent=6_000, tax=0),
    "81 profit 10,600 + 72 pension 14,000": home(O, {"age": 81, T: 10_600}, {"age": 72, P: 14_000}, tax=0),
    "81 pension 11,000 profit 17,000 tax 4,500": home(O, {"age": 81, P: 11_000, T: 17_000}, tax=4_500),
    "81 profit 12,000 total 27,819": home(O, {"age": 81, T: 12_000, P: 15_819}, rent=20_000, tax=0),
    "81 profit 12,000 total 27,821": home(O, {"age": 81, T: 12_000, P: 15_821}, rent=20_000, tax=0),
    "81 pay 27,700 pension 10,600": home(O, {"age": 81, E: 27_700, P: 10_600}, rent=20_000, tax=0),
    "Wales 80 profit 10,800 rent 8,000 interest 4,000 + 78 (student in home)": home("WALES", fams=[[dict(age=80, is_claimant_or_partner=True, would_claim_marriage_allowance=True, **{T: 10_800, R: 8_000, "savings_interest_income": 4_000}), dict(age=78, is_claimant_or_partner=True, would_claim_marriage_allowance=True, **{T: 7_100, P: 5_500, "dividend_income": 3_200, "savings_interest_income": 4_000})], [dict(age=20)]], tax=1_200),
    "Scotland pension 43,000": home("SCOTLAND", {"age": 81, P: 43_000}),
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


def test_reader():
    import pytest

    law_homes = older() + ranges()
    drawn = mixed()
    jobs = [[law_homes, 2015, OUT], [law_homes, 2015, OUT[::-1]], [list(NAMED.values()), 2015, OUT], [drawn, 2015, OUT], [drawn, 2015, OUT[::-1]], [law_homes[:300] + drawn, 2016, OUT], [drawn, 2017, OUT], [drawn, 2020, OUT]]
    got = on_commits(jobs, BEFORE)
    lines = ["TABLE"]
    # Hand sums: Pension Credit, Housing Benefit and Council Tax Reduction income.
    h0 = got["head"][0]
    per = 0
    notleast, stats, bad = [], {}, []
    for i, h in enumerate(law_homes):
        fam = h["fams"][0]
        ids = range(per, per + len(fam))
        per += len(fam)
        elect = [bool(h0[EL][k]) for k in ids]
        right = law(fam, elect)
        tax = sum(h0["income_tax"][k] for k in ids)
        if abs(tax - least(fam)) > 0.05:
            notleast.append((round(tax - least(fam), 2), show(h), elect))
        for name, want in ((PCI, right[0]), (HBI, right[0]), (CTI, right[1])):
            if name == CTI and h["house"]["country"] == "NORTHERN_IRELAND":
                continue
            gaps = {}
            for label in got:
                v = got[label][0]
                if v[name] is None:
                    break
                w = want
                if name != PCI:
                    if v["guarantee_credit"][i] > 0:
                        w = v[name][i] if label == "head" else None
                        w = 0
                    else:
                        w = want + v["savings_credit"][i]
                gaps[label] = abs(v[name][i] - max(0, w))
            if len(gaps) < 3:
                continue
            kind = ("transfer" if any(elect) else "none", name[:7])
            s = stats.setdefault(kind, dict(n=0, main_off=0, before_off=0, head_off=0, before_further=0, head_further=0))
            s["n"] += 1
            for label in got:
                s[label + "_off"] += gaps[label] > 0.06
            s["before_further"] += gaps["before"] > gaps["main"] + 0.06
            if gaps["head"] > gaps["main"] + 0.06:
                s["head_further"] += 1
                bad.append((round(gaps["head"] - gaps["main"], 2), name[:5], show(h), elect, "law", round(want, 2), "main", got["main"][0][name][i], "head", h0[name][i]))
    lines.append(f"~{len(law_homes)} homes with hand sums; head's family tax not the least in {len(notleast)}: {notleast[:3]}")
    for k, s in sorted(stats.items()):
        lines.append(f"~HAND {k} {s}")
    bad.sort(key=lambda x: -x[0])
    lines += [f"~  FURTHER {x}" for x in bad[:14]]
    for a, b, homes in ((0, 1, law_homes), (3, 4, drawn)):
        w, o = moves(got["head"][a], got["head"][b], homes, OUT)
        wm, om = moves(got["main"][a], got["main"][b], homes, OUT)
        lines.append(f"~ORDER of calculation, head: {len(w)} homes differ {o}; main {len(wm)} {om}")
    for i, name in enumerate(NAMED):
        lines.append(f"~NAMED {name}: " + " | ".join(label + " " + " ".join(f"{got[label][2][k][i]:.2f}" for k in (HBI, PCI, "pension_credit", "housing_benefit", "council_tax_reduction", "household_net_income") if got[label][2][k] is not None) for label in ("main", "before", "head")))
    for job, year, homes in ((0, 2015, law_homes), (3, 2015, drawn), (5, 2016, law_homes[:300] + drawn), (6, 2017, drawn), (7, 2020, drawn)):
        for old in ("before", "main"):
            w, o = moves(got[old][job], got["head"][job], homes, OUT)
            lines.append(f"~MOVE {year} {old} to head: {len(w)} of {len(homes)} homes (down, up, least, most) {o}"[:790])
            nobody = [i for i in w if not any(p["age"] >= 78 for f in homes[i]["fams"] for p in f)]
            if nobody:
                lines.append(f"~   without a person of 78: {[(show(homes[i]), w[i]) for i in nobody[:3]]}")
            if job == 3:
                for i in sorted(w, key=lambda i: -max(abs(x) for x in w[i].values()))[:5]:
                    lines.append(f"~   {show(homes[i])} {w[i]}")
                if old == "before":
                    plain = [i for i in w if not any(p.get(T, 0) > 0 for f in homes[i]["fams"] for p in f)]
                    lines.append(f"~   moved by the repair with no profit: {[(show(homes[i]), w[i]) for i in plain[:3]]}")
    pytest.fail("\n".join(lines), pytrace=False)


if __name__ == "__main__":
    work(*sys.argv[2:])
