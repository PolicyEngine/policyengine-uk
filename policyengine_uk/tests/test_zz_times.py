"""Throwaway timings."""

import cProfile
import io
import pstats
import sys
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


def depth(real_trial, monkeypatch, years, asks, homes):
    """The deepest Python stack below this frame, less the frames added here."""
    out = []
    run = Simulation._run_formula
    deepest = [0, ""]

    def measuring(sim, variable, population, period):
        f, k, extra = sys._getframe(), 0, 0
        while f is not None:
            k += 1
            extra += f.f_code is measuring.__code__
            f = f.f_back
        if k - extra - base > deepest[0]:
            deepest[:] = [k - extra - base, chain(sim) + " " + variable.name]
        return run(sim, variable, population, period)

    f, base = sys._getframe(), 0
    while f is not None:
        base += 1
        f = f.f_back
    monkeypatch.setattr(Simulation, "_run_formula", measuring)
    for year in years:
        for ask in asks:
            deepest[:] = [0, ""]
            try:
                t.simulated(homes, year).calculate(ask, year)
            except Exception as e:
                deepest[1] = "ERROR " + str(e)[:80]
            out.append(f"{year} {ask}: {deepest}")
    monkeypatch.setattr(Simulation, "_run_formula", run)
    return [f"base {base}"] + out


def test_depth(monkeypatch):
    sys.setrecursionlimit(6000)
    homes = t.drawn_couples(3, 150)
    asks = [t.NET, "tax_credits_applicable_income", "council_tax_benefit"]
    years = (2018, 2022, 2026)
    out = ["trial"] + depth(True, monkeypatch, years, asks, homes)
    monkeypatch.setattr(c, "_best_position", lambda person, period, first, *_: first)
    out += ["no trial"] + depth(False, monkeypatch, years, asks, homes)
    pytest.fail("\n".join(out))


def test_times(monkeypatch):
    sys.setrecursionlimit(6000)
    out = []
    t.simulated(t.drawn_couples(5, 5), 2018).calculate(t.NET, 2018)
    real, run = c._best_position, Simulation._run_formula
    counts = {}
    for year in (2018, 2026):
     for label in ("trial", "no trial"):
        monkeypatch.setattr(c, "_best_position", real if label == "trial" else lambda person, period, first, *_: first)
        for mode in ("time", "count"):
            s = t.simulated(t.drawn_couples(3, 600), year)
            b = time.time()
            s.calculate(c.ELECTION, year)
            d = time.time()
            if mode == "count":
                n = counts[label] = Counter()

                def counting(sim, variable, population, period):
                    n[chain(sim)] += 1
                    n[variable.name] += 1
                    return run(sim, variable, population, period)

                monkeypatch.setattr(Simulation, "_run_formula", counting)
            p = cProfile.Profile()
            if mode == "profile":
                p.enable()
            s.calculate(t.NET, year)
            p.disable()
            e = time.time()
            monkeypatch.setattr(Simulation, "_run_formula", run)
            out.append(f"{year} {label} {mode}: elect {d - b:.2f} rest {e - d:.2f}")
    a, b = counts["trial"], counts["no trial"]
    out += [f"{k}: {a[k]} {b[k]}" for k in sorted(set(a) | set(b), key=lambda k: b[k] - a[k])[:8]]
    pytest.fail("\n".join(out))


def test_drops(monkeypatch):
    """Which inputs set on branches drop what, after the election."""
    sys.setrecursionlimit(6000)
    out = []
    drop = Simulation._drop_values_that_may_depend_on
    for label in ("trial", "no trial"):
        if label != "trial":
            monkeypatch.setattr(c, "_best_position", lambda person, period, first, *_: first)
        s = t.simulated(t.drawn_couples(4, 40), 2018)
        s.calculate(c.ELECTION, 2018)
        n, ex = Counter(), {}

        def logging(sim, variable, period):
            h = sim._get_store_history()
            k = (chain(sim), variable)
            stored = {str(p): v for p, v in h._first_stored.get(variable, {}).items()}
            got = drop(sim, variable, period)
            n[k] += got
            ex.setdefault(k, (stored, h._first_derived.get(variable), h._unknown_sources_since, got))
            return got

        monkeypatch.setattr(Simulation, "_drop_values_that_may_depend_on", logging)
        s.calculate(t.NET, 2018)
        monkeypatch.setattr(Simulation, "_drop_values_that_may_depend_on", drop)
        out.append(label)
        out += [f"{k} {v} {str(ex[k])[:160]}" for k, v in n.most_common(14)]
    pytest.fail("\n".join(out), pytrace=False)
