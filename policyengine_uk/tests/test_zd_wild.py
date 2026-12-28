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
    short = {"council_tax_reduction_liable_person": "liab", "council_tax_reduction_individual_non_dep_deduction_eligible": "nd", "council_tax_reduction_individual_non_dep_deduction": "amt", "council_tax_reduction_joint_liability_share": "sh", "council_tax_reduction_claimant_benunit": "cl", "council_tax_reduction_non_dep_deductions": "cut", "simulated_council_tax_reduction_benunit": "ctr", "excluded student": "stu", "is_claimant_or_partner": "cp"}
    f = lambda v: v if isinstance(v, str) else " ".join(f"{x:g}" for x in v)
    for i in b:
        lines.append(f"@@{i} " + "; ".join(f"{s} {f(b[i][k])}" + ("" if b[i][k] == a[i][k] else f" => {f(a[i][k])}") for k, s in short.items()))
    pytest.fail("\n".join(lines), pytrace=False)
