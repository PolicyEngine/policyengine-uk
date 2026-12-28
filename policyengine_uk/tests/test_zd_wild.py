import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

BASE = "79a448f351230d814cdda590aab320f93b6bdfc5"


def test_wild(tmp_path):
    here = Path(__file__).resolve()
    root = here.parents[2]
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", BASE], check=True)
    old = tmp_path / "base"
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(old), BASE], check=True)
    results = []
    for tree in (old, root):
        out = tmp_path / f"{tree.name}.json"
        r = subprocess.run([sys.executable, str(here.with_name("zd_wild.py")), str(out)], cwd=tree,
                           env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        if r.returncode:
            pytest.fail(f"{tree}\n" + r.stderr[-3000:], pytrace=False)
        results.append(json.loads(out.read_text()))
    sys.path.insert(0, str(here.parent))
    b, a = results
    lines = []
    for i in b:
        lines.append(f"@@ {i}")
        for k in a[i]:
            lines.append(f"  {k}: {b[i].get(k)}" + ("" if b[i].get(k) == a[i][k] else f"  ==> {a[i][k]}"))
    pytest.fail("\n".join(lines), pytrace=False)
