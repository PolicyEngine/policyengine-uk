"""Prints a comparison and then fails on purpose. Not for merging."""

import time

import numpy as np
import pytest

from policyengine_uk.tests.weigh_3628_homes import *
from policyengine_uk.tests.weigh_3628_law import *

ALL = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]
GROUPS = {
    "s1": (lambda: draw(36291, 1500, ["SCOTLAND"]), (2021,), True),
    "s2": (lambda: draw(36292, 1500, ["SCOTLAND"]), (2021,), True),
    "s3": (lambda: draw(36293, 1500, ["SCOTLAND"]), (2021,), True),
    "s4": (lambda: draw(36294, 1500, ["SCOTLAND"]), (2021,), True),
    "ni": (lambda: draw(36295, 800, ["NORTHERN_IRELAND"], children="maybe"), (2020, 2021), True),
    "care": (lambda: draw(36296, 600, ALL, childcare=True), (2020, 2021), False),
}


@pytest.mark.parametrize("group", list(GROUPS))
def test_weigh(group):
    make, years, own = GROUPS[group]
    homes = make()
    out = [""]
    for year in years:
        v, law, months, f, checks = compare(homes, year, own)
        out.append(f"## {group} {year} n={len(homes)} " + " ".join(f"{k}={x:.2f}" for k, x in checks.items()))
        for key in v["main"]:
            t = tally(v, law, key)
            if t["still"].sum() < len(homes):
                out.append(f"{key}: {t['text']}")
        net = tally(v, law, "household_net_income")
        if year == 2021:
            on = months["5"] > 0.005
            some = on.any(axis=1) & ~on.all(axis=1)
            new = some & (v["main"]["universal_credit"] < 0.005)
            out.append(f"some months only {some.sum()}, nil on main {new.sum()}; under a penny {((v['pr']['universal_credit'] > 0) & (v['pr']['universal_credit'] < 0.01)).sum()}")
            for key in ("scottish_child_payment", "northern_ireland_energy_payment", "tax_free_childcare"):
                m = np.abs(v["pr"][key] - v["main"][key]) > 0.005
                if m.any():
                    g = net["gain"][m]
                    out.append(f"where {key} moves ({m.sum()}): net income nearer {(g > 0.01).sum()} further {(g < -0.01).sum()} from {g.min():.2f} to {g.max():.2f}; law months {sorted(on[m].sum(axis=1).tolist())[:40]}")
        for key, top in (("household_net_income", 2), ("universal_credit", 1)):
            t = tally(v, law, key)
            for i in [j for j in np.argsort(t["gain"]) if t["far"][j]][:top]:
                h = homes[i]
                out.append(f"FAR {key[:9]} #{i} {h['area']} {h['tenure'][:12]} rent {h['rent']} ct {h['council_tax']} sav {h['savings']} " + str(h["people"]).replace("'", ""))
                out.append("  main/pr/law " + " | ".join(f"{k[:14]} {v['main'][k][i]:.2f} {v['pr'][k][i]:.2f} {law['5'][k][i]:.2f}" for k in v["main"] if abs(v["main"][k][i] - v["pr"][k][i]) > 0.005))
    raise AssertionError("\n".join(out))
