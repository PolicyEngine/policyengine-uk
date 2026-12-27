"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, scan", [(1, 300, True), (2, 600, False), (3, 600, False), (4, 600, False)])
def test_a(seed, count, scan):
    x = compare(count, seed, scan=scan)
    raise AssertionError("\n" + "\n".join(summary(x, f"seed{seed}", most=5 if scan else 4) + [x["text"][i:i + 380] for i in range(0, min(len(x["text"]), 5000), 380)])) from None
