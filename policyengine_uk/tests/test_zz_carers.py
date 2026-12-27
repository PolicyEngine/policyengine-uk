"""Throwaway: homes with a carer on Universal Credit, before, here and by law."""
import numpy as np
import pytest
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_law import PAYMENTS, results


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_carers(seed):
    drawn = carer_homes(500, seed)
    b, h, law, awards, *_ = results(drawn)
    net = "household_net_income"
    moved = np.abs(h[net] - b[net]) > 0.005
    fb, fh = np.abs(b[net] - law[net]), np.abs(h[net] - law[net])
    worse = moved & (fh > fb + .01)
    lines = [f"CARERS {seed} homes {len(drawn)} moved {moved.sum()} worse {worse.sum()} off-law {(fh > .05).sum()} unmoved off {((fh > .05) & ~moved).sum()} max off {fh.max():.2f} dist {fb.sum():.0f}>{fh.sum():.0f}"]
    stats = []
    for v in PAYMENTS:
        d = h[v] - b[v]
        far = np.abs(h[v] - law[v]) > np.abs(b[v] - law[v]) + .01
        if (np.abs(d) > .005).any() or far.any():
            stats.append(f"{v[:20]}:{(d > .005).sum()}/{d.max():.2f}/{(d < -.005).sum()}/{d.min():.2f}/far{far.sum()}")
            for i in np.flatnonzero(far)[:1]:
                stats.append(f"[far {i} {b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}]")
    lines.append(" ".join(stats[:9])); lines.append(" ".join(stats[9:]))
    order = [i for i in np.argsort(-(fh - fb)) if worse[i]][:3] + [i for i in np.argsort(-fh) if fh[i] > .05][:3]
    for i in dict.fromkeys(order):
        lines.append(f"  {'WORSE' if worse[i] else 'off'} {i} {list(drawn[i][0])[0]} net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
    raise AssertionError("\n".join(x[i:i + 330] for x in lines for i in range(0, len(x), 330)))
