"""Throwaway: where the time goes in homes with carers."""
import collections
import time
import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_homes import homes, situation
from policyengine_core.simulations.simulation import Simulation as Core


@pytest.mark.parametrize("kind", ["carers", "plain"])
def test_profile(kind):
    drawn = carer_homes(120, 2) if kind == "carers" else homes(1500, 42)
    sim = Simulation(situation=situation(drawn))
    made = collections.Counter()
    real = Core.get_branch
    def spy(self, name="branch", *a, **k):
        path = self.branch_name + ">" + name.rstrip("_") if self.branch_name != "default" else name
        made[path] += name not in self.branches
        return real(self, name, *a, **k)
    calls = collections.Counter(); spent = collections.Counter(); stack = []
    run = Core._run_formula
    def timed(self, variable, population, period, *a, **k):
        t = time.time(); stack.append(0)
        try:
            return run(self, variable, population, period, *a, **k)
        finally:
            d = time.time() - t; inner = stack.pop()
            if stack: stack[-1] += d
            calls[variable.name] += 1; spent[variable.name] += d - inner
    Core.get_branch = spy; Core._run_formula = timed
    t = time.time()
    try:
        sim.calculate("household_net_income", 2021)
    finally:
        Core.get_branch = real; Core._run_formula = run
    lines = [f"PROFILE {kind} {len(drawn)} homes {time.time() - t:.1f}s branches {sum(made.values())} formulas {sum(calls.values())}"]
    lines += [f"B {n} {p}"[:300] for p, n in made.most_common(22)]
    lines += [f"C {n} {v} {spent[v]:.1f}s" for v, n in calls.most_common(8)]
    raise AssertionError("\n".join(lines))
