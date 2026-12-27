"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(11, 700, "tfc"), (12, 700, "tfc"), (13, 500, "carer"), (14, 700, "any")])
def test_a(seed, count, mode):
    x = compare(count, seed, mode=mode)
    raise AssertionError("\n" + "\n".join(summary(x, f"{mode}{seed}", most=3))) from None
