"""Throwaway: the comparison."""
import hashlib
import json
import numpy as np
import pytest
from policyengine_uk.tests.zz_homes import homes, odd_homes
from policyengine_uk.tests.zz_law import LAST, PAYMENTS, results


@pytest.mark.parametrize("seed", [51, 52, 53, 54, 55, 56, *range(61, 73)])
def test_compare(seed):
    drawn = [h for h in (homes if seed < 60 else odd_homes)(700, seed) if not any("universal_credit" in u for u in h[1].values())]
    b, h, law, awards, chosen, _ = results(drawn)
    net = "household_net_income"
    moved = np.abs(h[net] - b[net]) > 0.005
    far_b, far_h = np.abs(b[net] - law[net]), np.abs(h[net] - law[net])
    worse = moved & (far_h > far_b + 0.01)
    off = far_h > 0.05
    lines = [f"seed {seed} homes {len(drawn)} moved {moved.sum()} up {(h[net] > b[net] + .005).sum()} worse {worse.sum()} off-law {off.sum()} not moved but off {(off & ~moved).sum()}"]
    lines.append(f"DIGEST main {seed} " + " ".join(f"{b[v].astype(np.float32).sum():.1f}" for v in [*PAYMENTS, net]) + " net " + hashlib.md5(np.rint(b[net]).astype(int).tobytes()).hexdigest()[:10])
    scot = np.array([h_[2]["region"] == "SCOTLAND" for h_ in drawn])
    lines.append(f"scotland {scot.sum()} moved {(scot & moved).sum()} max up {(h[net]-b[net]).max():.2f} max down {(h[net]-b[net]).min():.2f} down {(h[net] < b[net]-.005).sum()}")
    stats = []
    losers = h[net] < b[net] - .005
    for v in PAYMENTS:
        d = h[v] - b[v]
        far = moved & (np.abs(h[v] - law[v]) > np.abs(b[v] - law[v]) + .01)
        if (np.abs(d) > .005).any():
            stats.append(f"{v[:20]}:{(d > .005).sum()}/{d.max():.2f}/{(d < -.005).sum()}/{d.min():.2f}/{far.sum()}/L{(losers & (d < -.005)).sum()}")
    lines.append("P1 " + " ".join(stats[:6]))
    lines.append("P2 " + " ".join(stats[6:]))
    region = np.array([h_[2]["region"] for h_ in drawn])
    lines.append("REG " + " ".join(f"{r}:{(moved & (region == r)).sum()}/{(region == r).sum()}" for r in sorted(set(region))) + f" eq-law {(moved & (far_h < .05)).sum()} near<1 {(moved & (far_h < 1)).sum()} max off {far_h[moved].max():.2f} gain sum {(h[net]-b[net]).sum():.0f} dist {far_b[moved].sum():.0f}>{far_h[moved].sum():.0f}")
    income = np.array([any(p.get("employment_income", 0) for p in h_[0].values()) for h_ in drawn])
    small = moved & (np.abs(h[net] - b[net]) < 12.01) & (h[net] < b[net])
    lines.append(f"KINDS moved with pay {(moved & income).sum()} without {(moved & ~income).sum()} down by at most 12 {small.sum()} down more {(moved & (h[net] < b[net] - 12.01)).sum()} uc-down>12 {((h['universal_credit'] < b['universal_credit'] - 12.01)).sum()}")
    w = [i for i in range(len(drawn)) if worse[i]]
    text = [lines[0], lines[1][:330] + lines[1][-14:], "ALL " + str(seed) + " " + " / ".join([lines[2], *stats]), lines[5] + " " + lines[6]]
    for i in w[:2]:
        text.append(f"home {i} WORSE net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
    for i in [i for i in np.argsort(-far_h) if far_h[i] > .05][:2]:
        text.append(f"  off {i} net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
    raise AssertionError(" @@ ".join(text))
