"""Throwaway comparison of main with this commit. Not for merging."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

MAIN = "3e1d734e204a40e327b9eda004c1a53c8058f0fa"
HERE = Path(__file__).resolve().parents[2]
W = Path(__file__).parent / "zz_reader_x_worker.py"


@pytest.mark.parametrize("years", ["2022,2024", "2025", "2026", "2027,2030"])
def test_crash(tmp_path, years):
    old = tmp_path / "main"
    for c in (["init", "-q", str(old)], ["-C", str(old), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], ["-C", str(old), "checkout", "-q", "FETCH_HEAD"]):
        subprocess.run(["git", *c], check=True)
    ps = []
    for name, tree in (("old", old), ("new", HERE)):
        out = tmp_path / f"{name}.json"
        ps.append((out, subprocess.Popen([sys.executable, str(W), str(out), years], cwd=tree, env=dict(os.environ, PYTHONPATH=str(tree)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    got = []
    for out, p in ps:
        log = p.communicate()[0]
        assert p.returncode == 0, log[-2000:]
        got.append(json.loads(out.read_text()))
    a, b = got
    errs = [f"{k}: main {a[k]} | here {b[k]}" for k in a if isinstance(a[k], str) or isinstance(b[k], str)]
    tax = [f"{k}: {a[k]} > {b[k]}" for k in a if k.endswith("income_tax") and not isinstance(a[k], str)][:11]
    pytest.fail("\n".join([f"{years}: {len(a)} tries, errors main {sum(isinstance(v, str) for v in a.values())}, here {sum(isinstance(v, str) for v in b.values())}"] + [e[:380] for e in errs[:14]] + tax), pytrace=False)
