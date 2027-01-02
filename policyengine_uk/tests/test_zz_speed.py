"""Measures household net income; fails on purpose so that the numbers show."""
import random
import statistics
import time
from collections import Counter

from policyengine_uk import Simulation

Y = 2026


def draw(n, seed=3013):
    r = random.Random(seed)
    people, units, homes = {}, {}, {}
    for i in range(n):
        old, couple = r.random() < 0.2, r.random() < 0.5
        names = []
        for j in range(2 if couple else 1):
            p = f"p{i}_{j}"
            names.append(p)
            age = r.randint(67, 90) if old else r.randint(20, 64)
            f = {"age": age}
            if old:
                f["state_pension"] = r.choice([9_000, 11_500, 12_547])
                f["private_pension_income"] = r.choice([0, 0, 4_000, 9_000, 20_000])
                f["savings_interest_income"] = r.choice([0, 0, 200, 1_500])
                f["dividend_income"] = r.choice([0, 0, 0, 2_000])
                f["employment_income"] = r.choice([0] * 9 + [6_000])
            else:
                f["employment_income"] = r.choice([0, 9_000, 24_000, 38_000, 70_000])
            people[p] = {k: {Y: v} for k, v in f.items()}
        units[f"b{i}"] = {"members": names}
        homes[f"h{i}"] = {
            "members": names,
            "council_tax": {Y: 2_000},
            "rent": {Y: r.choice([0, 7_000])},
            "region": {Y: r.choice(["LONDON", "WALES", "SCOTLAND", "NORTH_EAST"])},
        }
    return {"people": people, "benunits": units, "households": homes}


def single(age, **facts):
    return {
        "people": {"a": {"age": {Y: age}, **{k: {Y: v} for k, v in facts.items()}}},
        "benunits": {"b": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "council_tax": {Y: 2_000}}},
    }


def count(situation):
    sim = Simulation(situation=situation)
    sim.trace = True
    sim.calculate("household_net_income", Y)
    seen = Counter()

    def walk(node):
        seen[node.name] += 1
        for child in node.children:
            walk(child)

    for tree in sim.tracer.trees:
        walk(tree)
    return sum(seen.values())


def seconds(situation, runs):
    out = []
    for _ in range(runs):
        sim = Simulation(situation=situation)
        start = time.process_time()
        sim.calculate("household_net_income", Y)
        out.append(time.process_time() - start)
    return round(statistics.median(out), 3), [round(x, 2) for x in out]


def test_speed():
    lines = []
    homes = {
        "worker": single(40, employment_income=30_000),
        "pensioner, pension only": single(72, state_pension=12_547),
        "pensioner, interest": single(
            72, state_pension=12_547, savings_interest_income=1_500
        ),
        "pensioner, pay and interest": single(
            72,
            state_pension=12_547,
            savings_interest_income=1_500,
            employment_income=6_000,
        ),
    }
    seconds(homes["worker"], 2)
    for name, home in homes.items():
        lines.append(f"{name}: {seconds(home, 7)} nodes {count(home)}")
    for n in (10_000, 60_000):
        lines.append(f"{n} homes: {seconds(draw(n), 5 if n < 20_000 else 3)}")
    raise AssertionError("SPEED " + " | ".join(lines))
