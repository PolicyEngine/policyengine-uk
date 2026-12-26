"""Throwaway table. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def law(wages, d, gift, limit=31785.0):
    """ITA 2007 ss. 8, 10, 35, 414, 424, 425; ITTOIA 2005 s. 397, 2015-16."""
    g = gift * 1.25
    pa = max(0, 10600 - max(0, wages + d - g - 100000) / 2)
    tw = max(0, wages - pa)
    td = max(0, d - max(0, pa - wages))
    band = lambda a, b, lo, hi: max(0, min(b, hi) - max(a, lo))
    L, T = limit + g, 150000 + g
    t = 0.2 * band(0, tw, 0, L) + 0.4 * band(0, tw, L, T) + 0.45 * band(0, tw, T, 1e9)
    t += 0.1 * band(tw, tw + td, 0, L) + 0.325 * band(tw, tw + td, L, T) + 0.375 * band(tw, tw + td, T, 1e9)
    return t - 0.1 * td, max(0, 0.2 * g - t)


def test_charge_2015():
    rng = np.random.default_rng(425)
    people = [(round(float(rng.choice([0, 1]) * rng.uniform(0, 40000)), 2), round(float(rng.choice([rng.uniform(0, 12000), rng.uniform(0, 90000)])), 2), round(float(rng.choice([rng.uniform(0, 6000), rng.uniform(0, 60000)])), 2)) for _ in range(600)]
    y = 2015
    s = Simulation(situation=dict(
        people={f"p{i}": {"age": {y: 45}, "employment_income": {y: w}, "dividend_income": {y: d}, "gift_aid": {y: g}} for i, (w, d, g) in enumerate(people)},
        benunits={f"b{i}": {"members": [f"p{i}"]} for i in range(600)},
        households={f"h{i}": {"members": [f"p{i}"], "region": {y: "LONDON"}} for i in range(600)}))
    c = np.asarray(s.calculate("gift_aid_charge", y), float)
    hand = np.array([law(*p) for p in people])
    more, less = c > hand[:, 1] + 0.05, c < hand[:, 1] - 0.05
    t = [f"law charges {(hand[:, 1] > 0).sum()}, model {(c > 0).sum()}, above the law {more.sum()}, below {less.sum()}, largest above {(c - hand[:, 1]).max():.2f}, largest below {(hand[:, 1] - c).max():.2f}"]
    t += [f"{people[i]}: model {c[i]:.2f} law {hand[i, 1]:.2f}" for i in list(np.flatnonzero(more)[:8]) + list(np.flatnonzero(less)[:4])]
    pytest.fail("\n".join(t), pytrace=False)
