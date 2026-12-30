import collections
import time

from policyengine_uk import simulation as module
from policyengine_uk.tests import test_pension_credit_housing_costs_by_clause as m


def test_probe():
    own = module.separate_households
    runs, spent, asked, calls = (collections.Counter() for _ in range(4))
    keys = collections.defaultdict(set)
    depth = [0]

    def wrapped(simulation, variable, period, first, answers, run, needed=None):
        calls[variable.name] += 1
        start = time.time()
        inner = [0.0]

        def counted():
            runs[variable.name] += 1
            return run()

        depth[0] += 1
        try:
            return own(simulation, variable, period, first, answers, counted, needed)
        finally:
            depth[0] -= 1
            spent[variable.name] += time.time() - start
            for key in answers.asked:
                keys[variable.name].add(str(key[0]))

    out = []
    module.separate_households = wrapped
    try:
        for number in (20, 40, 80):
            for c in (runs, spent, calls):
                c.clear()
            keys.clear()
            sim = m.simulate_tables(m.households(2020, number, False), 2015)
            start = time.time()
            sim.calculate("household_net_income", 2015)
            out.append(f"ASK homes={number} total={time.time() - start:.0f}s runs={sum(runs.values())}")
            for name, n in runs.most_common(22):
                out.append(
                    f"ASK {number} {name}: calls={calls[name]} runs={n} secs={spent[name]:.1f} keys={len(keys[name])} {sorted(keys[name])[:40]}"
                )
            for line in out[-23:]:
                print(line, flush=True)
    finally:
        module.separate_households = own
    raise AssertionError("\n" + "\n".join(out))
