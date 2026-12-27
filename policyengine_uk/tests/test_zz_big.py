"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import compare, summary  # noqa: E402


@pytest.mark.parametrize("seed, count, mode", [(401, 700, "any"), (402, 700, "any"), (403, 700, "any"), (404, 700, "any"), (405, 700, "ctr"), (406, 700, "tfc"), (407, 500, "carer")])
def test_a(seed, count, mode):
    x = compare(count, seed, mode=mode)
    text = "\n".join(t for t in summary(x, f"{mode}{seed}", most=2) if not t.startswith(("TIGHT", "LOSER", "VARIES")))
    raise AssertionError("\n" + "\n".join(t[i:i + 385] for t in text.split("\n") for i in range(0, max(len(t), 1), 385))) from None
