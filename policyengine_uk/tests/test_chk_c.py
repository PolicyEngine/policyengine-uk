"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(11, 700, "tfc"), (12, 700, "tfc"), (15, 700, "tfc"), (14, 700, "any"), (13, 300, "carer")])
def test_c(seed, count, mode):
    x = compare(count, seed, mode=mode)
    raise AssertionError("\n" + "\n".join(summary(x, f"{mode}{seed}", most=2))) from None
