"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import NET, compare, home_text, show, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(21, 600, "any"), (22, 600, "any"), (31, 700, "ctr"), (32, 700, "ctr")])
def test_g(seed, count, mode):
    x = compare(count, seed, mode=mode)
    b, h, law = x["b"], x["h"], x["law"]
    d = h[NET] - b[NET]
    lines = summary(x, f"{mode}{seed}", most=0)[:4]
    moved = np.abs(d) > .005
    lines.append(f"down>12 {int((d < -12.01).sum())} of them CTR down {int(((d < -12.01) & (h['council_tax_benefit'] < b['council_tax_benefit'] - .02)).sum())}")
    for tag, some in (("OFFMOVED", np.flatnonzero(moved & (np.abs(h[NET] - law[NET]) > .13))), ("CTR", [i for i in np.argsort(d) if h["council_tax_benefit"][i] < b["council_tax_benefit"][i] - .02 and d[i] < -12][:5])):
        for i in some[:5]:
            t = f"{tag} {i} net {b[NET][i]:.2f}/{h[NET][i]:.2f}/{law[NET][i]:.2f} noclaim {x['options'][0][i]:.2f} " + show(x, i) + " || " + home_text(x, i)
            lines += [t[j:j + 380] for j in range(0, min(len(t), 1140), 380)]
    raise AssertionError("\n" + "\n".join(lines)) from None
