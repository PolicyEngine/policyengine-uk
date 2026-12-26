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
    years = (2016, 2018, 2022, 2026, 2030)
    out = ["trial"] + depth(True, monkeypatch, years, asks, homes)
    monkeypatch.setattr(c, "_better_of_both", lambda person, period, first, choosing: first)
    out += ["no trial"] + depth(False, monkeypatch, years, asks, homes)
    pytest.fail("\n".join(out))


def test_times(monkeypatch):
    sys.setrecursionlimit(6000)
    out = []
    t.simulated(t.drawn_couples(5, 5), 2018).calculate(t.NET, 2018)
    real, run = c._better_of_both, Simulation._run_formula
    counts = {}
    for label in ("trial", "no trial"):
        monkeypatch.setattr(c, "_better_of_both", real if label == "trial" else lambda person, period, first, choosing: first)
        for mode in ("time", "count", "profile"):
            s = t.simulated(t.drawn_couples(3, 600), 2018)
            b = time.time()
            s.calculate(c.ELECTION, 2018)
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
            s.calculate(t.NET, 2018)
            p.disable()
            e = time.time()
            monkeypatch.setattr(Simulation, "_run_formula", run)
            out.append(f"{label} {mode}: elect {d - b:.2f} rest {e - d:.2f}")
        o = io.StringIO()
        pstats.Stats(p, stream=o).sort_stats("tottime").print_stats(16)
        out += [r[:60] + r[-60:] for r in o.getvalue().split("\n") if r.strip()]
    a, b = counts["trial"], counts["no trial"]
    out += [f"{k}: {a[k]} {b[k]}" for k in sorted(set(a) | set(b), key=lambda k: b[k] - a[k])[:25]]
    pytest.fail("\n".join(out))
