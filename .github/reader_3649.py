"""Throwaway comparison of made-up homes on main and on #3649. Not for merging."""

import json
import os
import subprocess
import sys
from pathlib import Path
from random import Random

MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
T, P, E = "self_employment_income", "private_pension_income", "employment_income"
R, S, D = "property_income", "savings_interest_income", "dividend_income"
B = "blind_persons_allowance"
KINDS = (T, P, E, R, S, D)
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
DED, REL = "council_tax_reduction_tax_deduction", "marriage_allowance_relinquished"
OUT = [
    "personal_allowance", "income_tax", REL, "marriage_allowance", DED,
    "pension_credit_self_employment_deductions", "pension_credit_income",
    "guarantee_credit", "savings_credit", "pension_credit",
    "housing_benefit_applicable_income", "housing_benefit",
    "council_tax_reduction_applicable_income", "council_tax_reduction",
    "income_support_applicable_income", "income_support", "universal_credit",
    "household_net_income",
]


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = [f"p{i}_{f}_{j}" for j in range(len(fam))]
            for n, p in zip(m, fam):
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            s["benunits"][f"b{i}_{f}"] = {"members": m, "is_married": {year: len(fam) == 2}}
            every += m
        s["households"][f"h{i}"] = {
            "members": every,
            **{k: {year: v} for k, v in h["house"].items()},
        }
    return s


def work(source, target):
    import policyengine_uk
    from policyengine_uk import Simulation

    assert str(Path(policyengine_uk.__file__).parents[1]) == os.getcwd()
    out = []
    for homes, year, names, reform in json.loads(Path(source).read_text()):
        try:
            options = {"reform": reform} if reform else {}
            sim = Simulation(situation=build(homes, year), **options)
            out.append({n: [round(float(x), 3) for x in sim.calculate(n, year)] for n in names})
        except Exception as error:
            out.append({"error": f"{type(error).__name__}: {error}"[:500]})
    Path(target).write_text(json.dumps(out))


def compare(jobs):
    root = Path(__file__).resolve().parents[1]
    tmp = root.parent / "reader"
    tmp.mkdir()
    (tmp / "jobs.json").write_text(json.dumps(jobs))
    subprocess.run(["git", "-C", str(root), "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "-C", str(root), "worktree", "add", "-q", "--detach", str(tmp / "main"), MAIN], check=True)
    runs = {}
    for label, tree in {"main": tmp / "main", "head": root}.items():
        env = dict(os.environ, PYTHONPATH=str(tree), PYTHONWARNINGS="ignore")
        runs[label] = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "work", str(tmp / "jobs.json"), str(tmp / f"{label}.json")],
            cwd=tree, env=env, stderr=(tmp / f"{label}.err").open("w"),
        )
    for label, p in runs.items():
        if p.wait():
            sys.exit(label + (tmp / f"{label}.err").read_text()[-3000:])
    return [json.loads((tmp / f"{x}.json").read_text()) for x in ("main", "head")]


def home(nation, *fams, rent=14_000, tax=1_500):
    fams = [
        [{"is_claimant_or_partner": True, "would_claim_marriage_allowance": True, **p} for p in f]
        for f in fams
    ]
    return dict(fams=fams, house=dict(country=nation, tenure_type="RENT_FROM_COUNCIL", rent=rent, council_tax=tax))


def draw(n, seed, earners, wide):
    r = Random(seed)
    homes = []
    amount = lambda: r.choice([
        r.randint(1, 30_000), r.randint(8_000, 13_000), 9_540, 10_600, 10_630, 10_660,
        r.randint(27_600, 27_900), 27_700, 27_701, 27_820,
    ])

    def person(age, kinds):
        p = {"age": age, **{k: amount() for k in kinds}}
        if r.random() < 0.06:
            p[B] = 2_290
        return p

    quiet = [[P], [P], [P], [P, R], [R], [], [P, R]] + ([[P, S], [P, D], [P, R, S, D]] if wide else [])
    busy = [[T], [E], [T, P], [E, P], [T, E], [T, R], [E, S]]
    for _ in range(n):
        fams = []
        for f in range(1 + (r.random() < 0.15)):
            fam = [person(r.randint(77, 92), r.choice(quiet))]
            if r.random() < 0.6:
                fam.append(person(r.randint(66, 92), r.choice(quiet)))
            if earners:
                fam[r.randrange(len(fam))].update(
                    {k: r.choice([1, -500, amount()]) if k == T else r.choice([1, amount()]) for k in r.choice(busy)}
                )
            fams.append(fam)
        homes.append(home(r.choice(NATIONS), *fams, rent=r.choice([5_000, 14_000, 20_000]), tax=r.choice([1_500, 4_500])))
    return homes


def people(homes):
    return [(i, f, j, p) for i, h in enumerate(homes) for f, fam in enumerate(h["fams"]) for j, p in enumerate(fam)]


def main():
    named = [
        ("issue: pension 10,660", home("ENGLAND", [{"age": 81, P: 10_660}])),
        ("pension 12,000 + pay 1", home("ENGLAND", [{"age": 81, P: 12_000, E: 1}])),
        ("profit 12,000", home("ENGLAND", [{"age": 81, T: 12_000}])),
        ("pension 20,000, spouse 70 pay 5,000", home("ENGLAND", [{"age": 81, P: 20_000, "would_claim_marriage_allowance": False}, {"age": 70, E: 5_000, "would_claim_marriage_allowance": False}])),
        ("body: blind trader 11,000", home("ENGLAND", [{"age": 81, T: 11_000, B: 2_290}], rent=10_000)),
        ("body: pension 10,600 / profit 12,000, 81/80", home("ENGLAND", [{"age": 81, P: 10_600}, {"age": 80, T: 12_000}], rent=10_000)),
        ("body: 79 / 72 profit 10,660 pay 3,000", home("ENGLAND", [{"age": 79}, {"age": 72, T: 10_660, E: 3_000}], rent=6_000)),
        ("body: profit 12,000 pension 15,000 rent 20,000", home("ENGLAND", [{"age": 81, T: 12_000, P: 15_000}], rent=20_000)),
        ("body: profit 12,000 pension 15,819 rent 20,000", home("ENGLAND", [{"age": 81, T: 12_000, P: 15_819}], rent=20_000)),
        ("body: Wales 80/78 with a student", home("WALES", [{"age": 80, T: 10_800, R: 8_000, S: 4_000}, {"age": 78, T: 7_100, P: 5_500, D: 3_200, S: 4_000}], rent=14_000)),
    ]
    rate_homes = [home("ENGLAND", [{"age": 81, P: x}], rent=r) for x, r in ((20_000, 0), (12_000, 0), (25_000, 0), (12_000, 14_000), (15_000, 14_000))]
    rate_homes += [home("ENGLAND", [{"age": 81, P: 15_000}, {"age": 70, P: 15_000}], rent=0)]
    quiet, wide, busy = draw(900, 1, False, False), draw(400, 2, False, True), draw(500, 3, True, True)
    amount = "gov.hmrc.income_tax.allowances.personal_allowance.born_before_6_april_1938.amount"
    jobs = [([h for _, h in named], 2015, OUT, None), (rate_homes, 2015, ["marginal_tax_rate", "household_net_income"], None),
            (quiet, 2015, OUT, None), (wide, 2015, OUT, None), (busy, 2015, OUT, None)]
    years = (2016, 2017, 2019, 2022, 2026, 2030)
    jobs += [(draw(60, 100 + y, y % 2 == 0, True), y, OUT, None) for y in years]
    old, new = compare(jobs)
    for k, (a, b) in enumerate(zip(old, new)):
        if "error" in a or "error" in b:
            print("ERROR in job", k, a.get("error"), "|", b.get("error"))

    print("\n== named homes (main -> head; person values by person)")
    pos = 0
    for i, (label, h) in enumerate(named):
        n = len(h["fams"][0])
        print(label)
        for v in OUT:
            a, b = old[0][v], new[0][v]
            k = slice(pos, pos + n) if len(a) != len(named) else slice(i, i + 1)
            print("   ", v, a[k], "->", b[k]) if a[k] != b[k] or v in ("personal_allowance", "housing_benefit", "pension_credit", "pension_credit_self_employment_deductions", "housing_benefit_applicable_income") else None
        pos += n

    print("\n== marginal tax rate, 2015: main", old[1], "\n   head", new[1])

    for label, k, homes in (("no earnings, pension and rent", 2, quiet), ("no earnings, all sources", 3, wide)):
        rows, a, b = people(homes), old[k], new[k]
        wrong, further, nearer, worst, tax_up, bad_total = 0, 0, 0, [], 0, 0
        fams = {}
        for q, (i, f, j, p) in enumerate(rows):
            total = sum(p.get(x, 0) for x in KINDS)
            pa = 10_600 - max(0, int((total - 100_000 + 1) // 2))
            if p["age"] >= 78:
                pa = max(pa, 10_660 - 0.5 * max(0, total - 27_700))
            wrong += abs(b["personal_allowance"][q] + b[REL][q] - pa) > 0.02
            fams.setdefault((i, f), []).append((q, p, pa))
        for n, members in enumerate(fams.values()):
            def hand(run):
                due = 0
                for q, p, pa in members:
                    others = [r for r, _, _ in members if r != q]
                    gets = any(run[REL][r] > 0 for r in others)
                    left = p.get(P, 0) - pa + run[REL][q] - p.get(B, 0)
                    due += max(0, 0.2 * max(0, left) - 212 * gets)
                return due
            if any(sum(p.get(x, 0) for x in KINDS) > 40_000 for _, p, _ in members):
                continue
            x, y = abs(a[DED][n] - hand(b)), abs(b[DED][n] - hand(b))
            further += y > x + 0.05
            nearer += y < x - 0.05
            if y > x + 0.05:
                worst.append((round(y - x, 2), round(hand(b), 2), a[DED][n], b[DED][n], [p for _, p, _ in members]))
            up = sum(b["income_tax"][q] - a["income_tax"][q] for q, _, _ in members)
            tax_up += up > 0.02
        print(f"\n== {label}: {len(homes)} homes, {len(rows)} people, {len(fams)} families")
        print("people whose allowance before transfer differs from s. 37 by hand:", wrong)
        print("families paying more income tax than on main:", tax_up)
        print("tax deducted in means tests against hand: nearer than main", nearer, "further", further)
        for w in sorted(worst, key=lambda w: -w[0])[:8]:
            print("   ", w)
        ch = [y - x for x, y in zip(a["household_net_income"], b["household_net_income"])]
        order = sorted(range(len(ch)), key=lambda i: ch[i])
        print("household net income change: up", sum(c > 0.02 for c in ch), "down", sum(c < -0.02 for c in ch), "min", ch[order[0]], "max", ch[order[-1]])
        for i in order[:4] + order[-3:]:
            print("   ", round(ch[i], 2), homes[i])

    a, b = old[4], new[4]
    print("\n== families with earnings, 2015:", len(busy), "homes; values that differ from main:",
          {v: sum(abs(x - y) > 0.02 for x, y in zip(a[v], b[v])) for v in OUT if any(abs(x - y) > 0.02 for x, y in zip(a[v], b[v]))})
    short = 0
    for q, (_, _, _, p) in enumerate(people(busy)):
        total = sum(p.get(x, 0) for x in KINDS)
        if p["age"] >= 78 and total < 27_820 and b["personal_allowance"][q] + b[REL][q] < 10_600.5:
            short += 1
    print("people of 78 or more under 27,820 of income still on 10,600:", short, "of", sum(p["age"] >= 78 and sum(p.get(x, 0) for x in KINDS) < 27_820 for *_, p in people(busy)))
    for y, a, b in zip(years, old[5:], new[5:]):
        print(y, "values that differ from main:", sum(abs(p - q) > 0.02 for v in OUT for p, q in zip(a[v], b[v])))


if __name__ == "__main__":
    work(*sys.argv[2:]) if sys.argv[1:2] == ["work"] else main()
