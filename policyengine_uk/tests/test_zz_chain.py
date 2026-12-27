"""Throwaway: prints what it finds and fails on purpose."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from chk_cmp import HERE, main_tree  # noqa: E402


@pytest.mark.parametrize("year", [2019, 2020, 2021, 2026])
def test_chain(year):
    env = {**os.environ, "PYTHONPATH": str(main_tree())}
    r = subprocess.run([sys.executable, str(HERE / "zz_chain.py"), str(year)], env=env, capture_output=True, text=True)
    text = r.stdout + r.stderr[-800:]
    raise AssertionError("\n" + "\n".join(t[i:i + 385] for t in text.split("\n") for i in range(0, max(len(t), 1), 385))) from None
