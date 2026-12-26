"""Throwaway: the comparison."""
import json
import numpy as np
import pytest
from policyengine_uk.tests.zz_homes import homes
from policyengine_uk.tests.zz_law import PAYMENTS, results


@pytest.mark.parametrize("seed", [11, 12, 13, 14])
def test_compare(seed):
    drawn = [h for h in homes(700, seed) if not any("universal_credit" in u for u in h[1].values())]
    b, h, law, awards, chosen, _ = results(drawn)
    net = "household_net_income"
    moved = np.abs(h[net] - b[net]) > 0.005
    far_b, far_h = np.abs(b[net] - law[net]), np.abs(h[net] - law[net])
    worse = moved & (far_h > far_b + 0.01)
    off = far_h > 0.05
    lines = [f"seed {seed} homes {len(drawn)} moved {moved.sum()} up {(h[net] > b[net] + .005).sum()} worse {worse.sum()} off-law {off.sum()} not moved but off {(off & ~moved).sum()}"]
    lines.append("sum " + " ".join(f"{v[:14]}:{b[v].sum():.0f}/{h[v].sum():.0f}/{law[v].sum():.0f}" for v in [*PAYMENTS, net]))
    lines.append("differ from law here " + " ".join(f"{v[:14]}:{(np.abs(h[v]-law[v])>.05).sum()}" for v in PAYMENTS))
    order = [i for i in np.argsort(-(far_h - far_b)) if worse[i]][:5] + [i for i in np.argsort(-far_h) if not worse[i]][:4]
    for i in order:
        lines.append(f"home {i} {'WORSE' if worse[i] else ''} net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
        lines.append("   " + json.dumps(drawn[i]).replace('"', "")[:380])
    raise AssertionError("\n".join(lines))
