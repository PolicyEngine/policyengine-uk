"""Throwaway timings."""

import time
from collections import Counter

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def chain(s):
    names = []
    while s is not None:
        names.append(s.branch_name)
        s = getattr(s, "parent_branch", None)
    return "/".join(names)


def test_times(monkeypatch):
    out, elections, runs = [], [], Counter()
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    real, run = c._better_of_both, Simulation._run_formula

    def better(person, *a):
        start = time.time()
        result = real(person, *a)
        elections.append(f"{chain(person.simulation)} {person.count} {time.time() - start:.1f}")
        return result

    def counting(sim, variable, population, period):
        runs[chain(sim)] += 1
        return run(sim, variable, population, period)

    monkeypatch.setattr(c, "_better_of_both", better)
    for n, label in ((1, "a"), (600, "a"), (600, "count")):
        if label == "count":
            monkeypatch.setattr(Simulation, "_run_formula", counting)
        s = t.simulated(t.drawn_couples(5, n), 2026)
        start = time.time()
        s.calculate(c.ELECTION, 2026)
        mid = time.time()
        first = runs.copy()
        runs.clear()
        s.calculate(t.NET, 2026)
        end = time.time()
        rest = runs.copy()
        runs.clear()
        s = t.simulated(t.drawn_couples(5, n), 2026)
        s.set_input(c.ELECTION, 2026, s.calculate("person_id", 2026) % 2 == 0)
        b = time.time()
        s.calculate(t.NET, 2026)
        out.append(f"{n} elect {mid - start:.2f} rest {end - mid:.2f} no trial {time.time() - b:.2f}")
    out += elections
    for name, k in (("elect", first), ("rest", rest), ("none", runs)):
        out.append(f"{name} {sum(k.values())}: " + "; ".join(f"{a}={b}" for a, b in k.most_common(9)))
    pytest.fail("\n".join(out))
