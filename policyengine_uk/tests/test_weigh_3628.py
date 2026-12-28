"""Prints a comparison and then fails on purpose. Not for merging."""

import time

import numpy as np
import pytest

from policyengine_uk.tests.weigh_3628_homes import *
from policyengine_uk.tests.weigh_3628_law import *

GROUPS = {
    "scot": lambda: draw(36281, 400, ["SCOTLAND"]),
    "rest": lambda: draw(36282, 200, ["WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]),
    "more_scot": lambda: draw(36283, 1500, ["SCOTLAND"]),
    "wales": lambda: draw(36284, 400, ["WALES"], children="maybe"),
}


@pytest.mark.parametrize("group", list(GROUPS))
def test_weigh(group):
    t0 = time.time()
    homes = GROUPS[group]()
    out = [""]
    for year in (2020, 2021):
        v, law, months, f, checks = compare(homes, year)
        out.append(f"## {group} {year} n={len(homes)} checks " + " ".join(f"{k}={x:.2f}" for k, x in checks.items()) + f" main total {v['main']['household_net_income'].sum():.2f}")
        for key in v["main"]:
            t = tally(v, law, key)
            if t["still"].sum() < len(homes):
                out.append(f"{key}: {t['text']}")
        if year == 2021:
            on = months["5"] > 0.005
            some = on.any(axis=1) & ~on.all(axis=1)
            new = some & (v["main"]["universal_credit"] < 0.005)
            out.append(f"award some months only {some.sum()}, of them nil on main {new.sum()}; tiny awards pr {((v['pr']['universal_credit'] > 0) & (v['pr']['universal_credit'] < 0.01)).sum()}")
        t = tally(v, law, "household_net_income")
        for i in [j for j in np.argsort(t["gain"]) if t["far"][j]][:2]:
            h = homes[i]
            out.append(f"FAR #{i} {h['area']} {h['tenure'][:12]} rent {h['rent']} ct {h['council_tax']} sav {h['savings']} {h['people']}")
            out.append("  main/pr/law " + " | ".join(f"{k[:14]} {v['main'][k][i]:.2f} {v['pr'][k][i]:.2f} {law['5'][k][i]:.2f}" for k in v["main"] if abs(v["main"][k][i] - v["pr"][k][i]) > 0.005 or abs(v["pr"][k][i] - law["5"][k][i]) > 0.01))
    out.append(f"{time.time() - t0:.0f}s")
    raise AssertionError("\n".join(out))
