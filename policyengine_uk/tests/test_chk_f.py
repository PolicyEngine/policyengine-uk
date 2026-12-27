"""Throwaway: prints what it finds and fails on purpose."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_bits import works  # noqa: E402
from test_chk_b import on_main  # noqa: E402


@pytest.mark.parametrize("which", ["w", "m"])
def test_f(which):
    here = works(which, 40)
    raise AssertionError(f"\nWORKS {which} here {here}\nMAIN {which} {on_main(works=[which, 40]).strip()}") from None
