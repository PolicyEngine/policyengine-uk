"""Throwaway: the comparison's totals over several draws."""
import collections
import numpy as np
import pytest
from policyengine_uk.tests.zz_homes import homes, odd_homes
from policyengine_uk.tests.zz_carers import carer_homes
from policyengine_uk.tests.zz_law import LAST, PAYMENTS, results


@pytest.mark.parametrize("first", [51, 61, 67, 1004, 1006])
def test_total(first):
    n, up, reg, off = collections.Counter(), {}, {}, []
    net = "household_net_income"
    big = [0.0, 0.0, 0.0, 0.0, 0.0]
    for seed in range(first, first + (6 if first < 1000 else 2)):
        drawn = [h for h in (homes if seed < 60 else odd_homes if seed < 1000 else lambda n, x: carer_homes(250, x - 1000))(700, seed) if not any("universal_credit" in u for u in h[1].values())]
        b, h, law, *_ = results(drawn)
        d = h[net] - b[net]
        moved = np.abs(d) > .005
        fb, fh = np.abs(b[net] - law[net]), np.abs(h[net] - law[net])
        region = np.array([x[2]["region"] for x in drawn])
        pay = np.array([any(p.get("employment_income", 0) for p in x[0].values()) for x in drawn])
        for k, v in dict(homes=moved | True, moved=moved, up=d > .005, down=d < -.005, small=(d < -.005) & (d > -12.01), worse=moved & (fh > fb + .01), equal=moved & (fh < .05), off=moved & (fh >= .05), unmoved_off=~moved & (fh >= .05), moved_pay=moved & pay, moved_nopay=moved & ~pay, oxford=LAST['oxford'], kept=LAST['kept'], kept_moved=LAST['kept'] & moved).items():
            n[k] += int(v.sum())
        big = [max(big[0], d.max()), min(big[1], d.min()), max(big[2], fh[moved].max()), big[3] + fb[moved].sum(), big[4] + fh[moved].sum()]
        for r in set(region):
            x = reg.setdefault(r, [0, 0]); x[0] += int((moved & (region == r)).sum()); x[1] += int((region == r).sum())
        for v in PAYMENTS:
            e = h[v] - b[v]
            far = moved & (np.abs(h[v] - law[v]) > np.abs(b[v] - law[v]) + .01)
            x = up.setdefault(v, [0, 0., 0, 0., 0, 0]); x[0] += int((e > .005).sum()); x[1] = max(x[1], round(e.max(), 2)); x[2] += int((e < -.005).sum()); x[3] = min(x[3], round(e.min(), 2)); x[4] += int(far.sum()); x[5] += int((e < -12.01).sum())
        for i in np.flatnonzero(fh > .05):
            off.append(f"off {seed}/{i} net {b[net][i]:.2f}/{h[net][i]:.2f}/{law[net][i]:.2f} " + " ".join(f"{v[:12]}:{b[v][i]:.2f}/{h[v][i]:.2f}/{law[v][i]:.2f}" for v in PAYMENTS if max(abs(b[v][i]-law[v][i]), abs(h[v][i]-law[v][i])) > .02))
    out = [f"TOTAL {first} {dict(n)}", f"big {[round(float(x), 2) for x in big]}", f"reg {reg}"]
    vs = list(up.items())
    out += ["pays " + " ".join(f"{k[:16]}:{[float(z) for z in v]}" for k, v in vs[i:i + 4]) for i in range(0, len(vs), 4)]
    raise AssertionError("\n".join(out + off[:8]))
