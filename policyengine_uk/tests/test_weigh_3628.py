"""Prints a comparison and then fails on purpose. Not for merging."""

import numpy as np
import pytest

from policyengine_uk.tests.weigh_3628_homes import *
from policyengine_uk.tests.weigh_3628_law import *

ALL = ["SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]
GROUPS = {
    "scot400+rest200": (lambda: draw(36281, 400, ["SCOTLAND"]) + draw(36282, 200, ["WALES", "NORTHERN_IRELAND", "NORTH_WEST", "EAST_MIDLANDS", "LONDON"]), True),
    "scot1500+s1": (lambda: draw(36283, 1500, ["SCOTLAND"]) + draw(36291, 1500, ["SCOTLAND"]), True),
    "s2+s3": (lambda: draw(36292, 1500, ["SCOTLAND"]) + draw(36293, 1500, ["SCOTLAND"]), True),
    "s4+ni": (lambda: draw(36294, 1500, ["SCOTLAND"]) + draw(36295, 800, ["NORTHERN_IRELAND"], children="maybe"), True),
    "care": (lambda: draw(36296, 600, ALL, childcare=True), False),
}


@pytest.mark.parametrize("group", list(GROUPS))
def test_why(group):
    make, own = GROUPS[group]
    homes = make()
    v, law, months, f, checks = compare(homes, 2021, own)
    capped = np.zeros(len(homes), bool)
    for s in ("pr", "eased_uplift"):
        capped |= by_home(run(homes, 2021, s), "uc_benefit_cap_reduction_after_floor", 2021) > 0.01
    out = [""]
    for key in ("household_net_income", "universal_credit"):
        t = tally(v, law, key)
        move = v["pr"][key] - v["main"][key]
        gains = {m: np.abs(v["main"][key] - x[key]) - np.abs(v["pr"][key] - x[key]) for m, x in law.items()}
        far, loose = t["far"], t["loose"]
        out.append(f"{group} {key} n={len(homes)}: nearer {t['near'].sum()} further {far.sum()} (cap {(far & capped).sum()}) same {t['still'].sum()} unsettled {loose.sum()} (cap {(loose & capped).sum()})")
        out.append(f"  moved in all {np.abs(move).sum():.0f}, unsettled share {np.abs(move[loose]).sum():.0f}, losing homes {(move < -0.01).sum()}; gap from law main {np.abs(v['main'][key] - law['5'][key]).sum():.0f} pr {np.abs(v['pr'][key] - law['5'][key]).sum():.0f}")
        if loose.any():
            out.append("  unsettled, gain by months without the floor: " + "; ".join(f"{m}: nearer {(g[loose] > 0.01).sum()} further {(g[loose] < -0.01).sum()} worst {g[loose].min():.2f}" for m, g in gains.items()))
        for m in ("4", "5", "6", "late"):
            g = gains[m]
            out.append(f"  {m}: nearer {(g > 0.01).sum()} further {(g < -0.01).sum()} worst {g.min():.2f} sum of worse {g[g < 0].sum():.0f} sum of better {g[g > 0].sum():.0f}")
    k = "scottish_child_payment"
    m = np.abs(v["pr"][k] - v["main"][k]) > 0.005
    if m.any():
        g = np.abs(v["main"][k] - law["5"][k]) - np.abs(v["pr"][k] - law["5"][k])
        out.append(f"{k} moves {m.sum()}: nearer {(g[m] > 0.01).sum()} further {(g[m] < -0.01).sum()}; pr over law {np.maximum(0, v['pr'][k] - law['5'][k])[m].sum():.0f}; main under law {np.maximum(0, law['5'][k] - v['main'][k])[m].sum():.0f}")
    raise AssertionError("\n".join(out))
