"""Throwaway look at which homes stop with an error. Not for merging."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
HERE = Path(__file__).resolve().parents[2]
W = Path(__file__).parent / "zz_reader_x_worker.py"
MODES = [("home-rate-household_net_income-0", 0), ("home-rate-household_net_income-0", 1), ("home-rate-income_tax-0", 0), ("home-pa-household_net_income-0", 0)]


@pytest.mark.parametrize("mode,main", MODES)
def test_crash(tmp_path, mode, main):
    tree = HERE
    if main:
        tree = tmp_path / "main"
        for c in (["init", "-q", str(tree)], ["-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], ["-C", str(tree), "checkout", "-q", "FETCH_HEAD"]):
            subprocess.run(["git", *c], check=True)
    out = tmp_path / "out.txt"
    p = subprocess.Popen([sys.executable, str(W), mode, str(out)], cwd=tree, env=dict(os.environ, PYTHONPATH=str(tree)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        log = p.communicate(timeout=960)[0][-300:]
    except subprocess.TimeoutExpired:
        p.kill()
        log = "stopped at 960 s"
    pytest.fail(f"{mode} on {'main' if main else 'this commit'}\n" + (out.read_text() if out.exists() else "") + log, pytrace=False)
