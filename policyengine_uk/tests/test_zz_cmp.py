"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(201, 500, "any"), (202, 500, "any"), (203, 400, "ctr"), (204, 400, "tfc")])
def test_a(seed, count, mode):
    x = compare(count, seed, mode=mode)
    text = "\n".join(summary(x, f"{mode}{seed}", most=3))
    raise AssertionError("\n" + "\n".join(t[i:i + 385] for t in text.split("\n") for i in range(0, max(len(t), 1), 385))) from None
