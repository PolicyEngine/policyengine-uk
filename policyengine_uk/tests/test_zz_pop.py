"""Throwaway: prints what it finds and fails on purpose."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_zz_speed import HERE, trees


@pytest.mark.parametrize("tree", ["main", "here", "main+", "here+"])
def test_pop(tree):
    env = {**os.environ, "PYTHONPATH": str(trees()[tree]) + ":" + str(HERE)}
    r = subprocess.run([sys.executable, str(HERE / "zz_pop.py")], env=env, capture_output=True, text=True)
    text = tree + " " + r.stdout[-6000:] + r.stderr[-800:]
    raise AssertionError("\n".join(text[i:i + 385] for i in range(0, len(text), 385))) from None
