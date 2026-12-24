"""Throwaway."""

from fractions import Fraction
from math import ceil

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.stochastic import splitmix64_uniform


def build(wealth, weights, sizes, ids, year=2026, country="ENGLAND"):
    people, households = {}, {}
    for h, (w, g, n, i) in enumerate(zip(wealth, weights, sizes, ids)):
        members = [f"p{h}_{j}" for j in range(n)]
        people |= {m: {"age": {year: 40}} for m in members}
        households[f"h{h}"] = {
            "members": members,
            "household_id": {year: int(i)},
            "total_wealth": {year: float(w)},
            "household_weight": {year: float(g)},
            "country": {year: country},
        }
    return Simulation(situation={"people": people, "households": households})


@pytest.mark.parametrize("seed", range(6))
def test_against_fractions(seed):
    r = np.random.default_rng(seed)
    n = 60
    wealth = r.choice([0, 0, 0, -5, 1, 7, 7, 100, 0.3], n)
    weights = r.choice([0, 0.1, 0.3, 1, 2.5, 1000.7], n)
    sizes = r.integers(1, 5, n)
    ids = r.permutation(500)[:n]
    year = [2015, 2024, 2026, 2030][seed % 4]
    got = build(wealth, weights, sizes, ids, year, ["ENGLAND", "SCOTLAND"][seed % 2]).calculate("household_wealth_decile", year)
    w32 = wealth.astype(np.float32)
    key = splitmix64_uniform(ids, salt=4)
    order = sorted(range(n), key=lambda i: (w32[i], key[i], ids[i]))
    p = [Fraction(float(np.float32(weights[i]))) * int(sizes[i]) for i in range(n)]
    t, c = sum(p), Fraction(0)
    for i in order:
        c += p[i]
        want = -1 if w32[i] < 0 else max(ceil(10 * c / t), 1)
        assert got[i] == want


@pytest.mark.parametrize("scale", [1, 2.0**-52])
def test_report_table(scale):
    got = build([1, 3, 0, 2], np.array([1, 1, 2.0**52, 2.0**52]) * scale, [1] * 4, [1, 2, 3, 4]).calculate("household_wealth_decile", 2026)
    print("K", got)
    assert got.tolist() == [5, 10, 5, 10]


def test_one_household():
    assert build([0], [1], [2], [0]).calculate("household_wealth_decile", 2026).tolist() == [10]
