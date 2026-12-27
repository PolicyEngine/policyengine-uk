"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(301, 700, "ctr"), (302, 700, "ctr"), (303, 700, "ctr"), (304, 700, "any")])
def test_a(seed, count, mode):
    x = compare(count, seed, mode=mode)
    text = "\n".join(t for t in summary(x, f"{mode}{seed}", most=0) if t.split()[0] in ("SUM", "TIGHT", "LOSER", "KEPT", "NEW", "FAR", "HARM"))
    raise AssertionError("\n" + "\n".join(t[i:i + 385] for t in text.split("\n") for i in range(0, max(len(t), 1), 385))) from None
