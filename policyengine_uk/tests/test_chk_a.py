"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed", [1])
def test_a(seed):
    x = compare(300, seed, scan=True)
    raise AssertionError("\n" + "\n".join(summary(x, f"seed{seed}") + [x["text"][i:i + 380] for i in range(0, min(len(x["text"]), 5000), 380)]))
