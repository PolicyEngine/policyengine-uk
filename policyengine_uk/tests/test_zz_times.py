"""Throwaway timings."""

import time
import traceback

import pytest

from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c


def test_times(monkeypatch):
    out, seen, calls = [], {}, []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)

    def better(person, period, first, choosing):
        path = [f"{f.filename.split('/')[-1][:-3]}:{f.lineno}" for f in traceback.extract_stack() if ("/variables/" in f.filename or "/utils/" in f.filename or "/scenarios/" in f.filename or f.filename.endswith("policyengine_uk/simulation.py")) and f.name not in ("calculate", "_calculate", "_run_formula")]
        sim, names = person.simulation, []
        while sim is not None:
            names.append(sim.branch_name)
            sim = getattr(sim, "parent_branch", None)
        seen.setdefault(" > ".join(path), []).append(f"{period}{names if len(names) > 1 else ''}")
        return first

    monkeypatch.setattr(c, "_better_of_both", better)
    for year in (2026, 2018):
        s = t.simulated(t.drawn_couples(3, 300), year)
        out += [f"build {year}: {v} {k}" for k, v in seen.items()]
        seen.clear()
        s.calculate(t.NET, year)
        out += [f"net {year}: {v} {k}" for k, v in seen.items()]
        seen.clear()
    pytest.fail("\n".join(x[:1800] for x in out))
