"""Throwaway: the comparison."""
import hashlib
import json
import numpy as np
import pytest
from policyengine_uk.tests.zz_homes import homes
from policyengine_uk.tests.zz_law import LAST, PAYMENTS, results


@pytest.mark.parametrize("seed", [11, 12, 13, 14, 15, 16])
def test_compare(seed):
    drawn = [h for h in homes(700, seed) if not any("universal_credit" in u for u in h[1].values())]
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
    for v in PAYMENTS:
        up, down = h[v] - b[v] > .005, b[v] - h[v] > .005
        far = moved & (np.abs(h[v] - law[v]) > np.abs(b[v] - law[v]) + .01)
        lines.append(f"PAY {seed} {v} up {up.sum()} max {(h[v]-b[v]).max():.2f} down {down.sum()} max {(b[v]-h[v]).max():.2f} further {far.sum()}")
    order = [i for i in np.argsort(-(far_h - far_b)) if worse[i]][:4] + [i for i in np.argsort(-far_h) if not worse[i]][:0]
    for i in order:
        lines.append(f"home {i} {'WORSE' if worse[i] else ''} net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
        lines.append("   " + json.dumps(drawn[i]).replace('"', "")[:240])
    raise AssertionError("\n".join(lines))


