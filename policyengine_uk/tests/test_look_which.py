"""Throwaway: which variables differ between no reform and one with no effect."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from test_look_data import REFORMS, data


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_look_which():
    year = 2030
    pair = []
    for name in ("none", "exempt"):
        simulation = Simulation(dataset=data(year), reform=REFORMS[name])
        old = np.asarray(simulation.calculate("age", year)).copy()
        simulation.set_input("age", year, old[::-1].copy())
        pair.append(simulation)
    net = [np.asarray(s.calculate("household_net_income", year)) for s in pair]
    who = np.flatnonzero(net[0] != net[1])
    lines = [f"people {who} old ages {old[who]} new {old[::-1][who]} gap {(net[0] - net[1])[who]}"]
    found = []
    for name in list(pair[0].tax_benefit_system.variables):
        stored = [s.get_holder(name).get_array(net_period(year), s.branch_name) for s in pair]
        if any(v is None for v in stored) or stored[0].dtype.kind not in "bif":
            continue
        gap = np.flatnonzero(np.asarray(stored[0]) != np.asarray(stored[1]))
        if len(gap):
            found.append(f"{name}:{len(gap)}")
    for start in range(0, len(found), 8):
        lines.append(" ".join(found[start : start + 8]))
    raise AssertionError("\n" + "\n".join(lines))


def net_period(year):
    from policyengine_core.periods import period

    return period(year)
