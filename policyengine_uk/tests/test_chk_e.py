"""Throwaway: prints what it finds and fails on purpose."""
import collections
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import NET, compare, home_text, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(21, 600, "any"), (22, 600, "any"), (23, 600, "any"), (24, 600, "any")])
def test_e(seed, count, mode):
    x = compare(count, seed, mode=mode)
    b, h = x["b"], x["h"]
    d = h[NET] - b[NET]
    kinds, first = collections.Counter(), {}
    for i in np.flatnonzero(d < -12.01):
        p, u, home = x["drawn"][i]
        t = " ".join(f"{v[:14]}{'+' if h[v][i] > b[v][i] else '-'}" for v in x["VARS"] if v != NET and abs(h[v][i] - b[v][i]) > .02)
        ages = [q["age"] for q in p.values()]
        key = f"{home['region'][:8]} {home.get('local_authority', '')} units{len(u)} old{sum(a > 65 for a in ages)} | {t}"
        kinds[key] += 1
        if key not in first or d[i] < d[first[key]]:
            first[key] = i
    lines = summary(x, f"{mode}{seed}", most=0)[:4]
    for key, n in kinds.most_common(40):
        i = first[key]
        moves = " ".join(f"{h[v][i] - b[v][i]:+.0f}" for v in x["VARS"] if v != NET and abs(h[v][i] - b[v][i]) > .02)
        lines.append(f"K {n} {key} | worst {d[i]:.2f}: {moves}"[:380])
    raise AssertionError("\n" + "\n".join(lines[:60])) from None
