"""Throwaway: which results differ between no reform and one with no effect."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from test_look_bits import NAMES, REFORMS, data


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_look_late():
    lines = []
    for year in (2017, 2030):
        found = {}
        for name in ("none", "exempt"):
            simulation = Simulation(dataset=data(year), reform=REFORMS[name])
            for variable in ("company_car_list_price", "age"):
                values = np.asarray(simulation.calculate(variable, year))
                simulation.set_input(variable, year, values[::-1].copy())
            found[name] = {
                v: np.asarray(simulation.calculate(v, year), dtype=float) for v in NAMES
            }
        for v in NAMES:
            gap = np.abs(found["none"][v] - found["exempt"][v])
            lines.append(f"{year} {v}: {(gap > 0).sum()} differ, by up to {gap.max():.4f}")
    raise AssertionError("\n" + "\n".join(lines))
