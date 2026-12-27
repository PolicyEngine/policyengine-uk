"""Which variables are worked out again in the parts' branches. Throwaway."""
import collections
import sys
import time

import zz_speed
from policyengine_uk import Simulation
from chk_draw import homes, situation

sys.setrecursionlimit(4000)
drawn = homes(260, 503, "any")
for i in (18, 29, 42):
    sim = Simulation(situation=situation([drawn[i]], 2021))
    count, seconds, stack = collections.Counter(), collections.Counter(), []
    changed, first = {}, {}
    original = Simulation._run_formula

    def run(self, variable, population, period):
        inside = "universal_credit_part" in self.branch_name
        begin = time.perf_counter()
        stack.append(0)
        value = original(self, variable, population, period)
        took = time.perf_counter() - begin
        own = took - stack.pop()
        if stack:
            stack[-1] += took
        if inside:
            count[variable.name] += 1
            seconds[variable.name] += own
            if value is not None and hasattr(value, "__len__"):
                changed.setdefault(variable.name, []).append([str(x) for x in value])
        return value

    Simulation._run_formula = run
    sim.calculate("household_net_income", 2021)
    Simulation._run_formula = original
    moved = {n for n, v in changed.items() if any(x != v[0] for x in v)}
    print(f"HOME {i} variables in parts {len(count)}, formulas {sum(count.values())}, own seconds {sum(seconds.values()):.2f}; differ between parts {len(moved)}")
    print("MOVED " + " ".join(sorted(moved)))
    print("MOST " + " ".join(f"{n}:{count[n]}:{1000 * s:.0f}" for n, s in seconds.most_common(75)))
