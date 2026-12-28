"""Prints a comparison and then fails on purpose. Not for merging."""

import time

import numpy as np

from policyengine_uk.tests.weigh_3628_homes import *


def test_what_moves():
    out = ["E  start"]
    t0 = time.time()
    homes = (
        draw(1, 90, ["SCOTLAND"])
        + draw(2, 40, ["WALES"])
        + draw(3, 30, ["NORTHERN_IRELAND"])
        + draw(4, 40, ["NORTH_WEST", "LONDON"])
    )
    for year in (2020, 2021):
        a, b = run(homes, year, "main"), run(homes, year, "pr")
        bad = 0
        moved = []
        for name, v in a.tax_benefit_system.variables.items():
            if v.definition_period != "year" or v.value_type is str:
                continue
            try:
                x, y = a.calculate(name, year), b.calculate(name, year)
                x, y = np.asarray(x.values), np.asarray(y.values)
            except Exception:
                bad += 1
                continue
            if x.dtype.kind in "OSU":
                d = x != y
                if d.any():
                    moved.append(f"{name}:{int(d.sum())}")
                continue
            d = y.astype(float) - x.astype(float)
            n = int((np.abs(d) > 0.005).sum())
            if n:
                moved.append(f"{name}:{n}[{d.min():.0f},{d.max():.0f}]")
        out.append(f"{year} unread {bad} {time.time() - t0:.0f}s")
        for k in range(0, len(moved), 7):
            out.append(" ".join(moved[k : k + 7]))
    raise AssertionError("\n".join(out))
