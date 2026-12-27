"""Throwaway: prints what it finds and fails on purpose."""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def test_prof():
    env = {**os.environ, "PYTHONPATH": str(HERE.parents[1]) + ":" + str(HERE)}
    r = subprocess.run([sys.executable, str(HERE / "zz_prof2.py")], env=env, capture_output=True, text=True)
    text = r.stdout + r.stderr[-800:]
    raise AssertionError("\n" + "\n".join(t[i:i + 385] for t in text.split("\n") for i in range(0, max(len(t), 1), 385))) from None
