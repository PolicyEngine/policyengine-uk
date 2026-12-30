import collections
import cProfile
import io
import pstats
import time

import numpy as np
from policyengine_core.simulations import Simulation as Core

from policyengine_uk.tests import test_pension_credit_housing_costs_by_clause as m


def costs(number):
    tables = m.households(2020, number, False)
    for k, unit in enumerate(tables["benunit"].values()):
        if max(tables["person"][name]["age"] for name in unit["members"]) >= 66:
            unit["pension_credit_eligible_housing_costs"] = [300, 2_000, 7_800][k % 3]
    return tables


def test_probe():
    count = collections.Counter()
    branches = collections.Counter()
    old, get = Core._run_formula, Core.get_branch

    def run(self, variable, *args, **kwargs):
        count[getattr(variable, "name", variable)] += 1
        return old(self, variable, *args, **kwargs)

    def branch(self, name, *args, **kwargs):
        branches[name] += 1
        return get(self, name, *args, **kwargs)

    Core._run_formula, Core.get_branch = run, branch
    out = []
    try:
        for number in (5, 10, 20, 40):
            for label, tables in (
                ("plain", m.households(2020, number, False)),
                ("costs", costs(number)),
            ):
                count.clear()
                branches.clear()
                start = time.time()
                sim = m.simulate_tables(tables, 2015)
                profile = cProfile.Profile() if number == 20 else None
                if profile:
                    profile.enable()
                sim.calculate("household_net_income", 2015)
                if profile:
                    profile.disable()
                out.append(
                    f"TIME homes={number} {label} {time.time() - start:.0f}s formulas={sum(count.values())} "
                    f"branches={sum(branches.values())} top={count.most_common(6)} b={branches.most_common(14)}"
                )
                print(out[-1], flush=True)
                if profile:
                    text = io.StringIO()
                    pstats.Stats(profile, stream=text).sort_stats("cumulative").print_stats(
                        "policyengine_uk", 45
                    )
                    out.append(text.getvalue())
                if time.time() - start > 300:
                    raise AssertionError("\n".join(out))
    finally:
        Core._run_formula, Core.get_branch = old, get
    raise AssertionError("\n".join(out))
