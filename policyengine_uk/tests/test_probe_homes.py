import collections
import time

import pytest
from policyengine_core.simulations import Simulation as Core

from policyengine_uk import Simulation

HOMES = {
    "one worker": ([dict(age=35, employment_income=25_000)], [[0]]),
    "family on UC": (
        [dict(age=35, employment_income=18_000), dict(age=33), dict(age=6), dict(age=3)],
        [[0, 1, 2, 3]],
    ),
    "pensioner couple": (
        [dict(age=78, state_pension_reported=9_000), dict(age=76, state_pension_reported=6_000)],
        [[0, 1]],
    ),
    "pensioners and son": (
        [
            dict(age=78, state_pension_reported=9_000),
            dict(age=76, state_pension_reported=6_000),
            dict(age=40, employment_income=20_000),
        ],
        [[0, 1], [2]],
    ),
    "three families": (
        [
            dict(age=70, state_pension_reported=8_000),
            dict(age=42, employment_income=16_000),
            dict(age=10),
            dict(age=23, employment_income=9_000),
        ],
        [[0], [1, 2], [3]],
    ),
}


def situation(homes, year):
    out = dict(people={}, benunits={}, households={})
    for h, (people, units) in enumerate(homes):
        names = [f"h{h}p{k}" for k in range(len(people))]
        for n, p in zip(names, people):
            out["people"][n] = {k: {year: v} for k, v in p.items()}
        for u, m in enumerate(units):
            out["benunits"][f"h{h}b{u}"] = dict(members=[names[i] for i in m])
        out["households"][f"h{h}"] = dict(
            members=names,
            region={year: "NORTH_WEST"},
            rent={year: 6_000},
            council_tax={year: 1_500},
        )
    return out


@pytest.mark.parametrize("year", [2015, 2018, 2023, 2026])
def test_probe(year):
    count = collections.Counter()
    old = Core.get_branch

    def branch(self, name, *a, **k):
        count[name] += 1
        return old(self, name, *a, **k)

    Core.get_branch = branch
    out = []
    try:
        cases = {k: [v] for k, v in HOMES.items()}
        cases["all five"] = list(HOMES.values())
        cases["twenty"] = list(HOMES.values()) * 4
        for name, homes in cases.items():
            for turn in range(2):
                count.clear()
                sim = Simulation(situation=situation(homes, year))
                start = time.time()
                sim.calculate("household_net_income", year)
                took = time.time() - start
            out.append(f"HOME {year} {name}: {took:.1f}s branches={sum(count.values())}")
            print(out[-1], flush=True)
    finally:
        Core.get_branch = old
    raise AssertionError("\n" + "\n".join(out))
