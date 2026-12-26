"""Throwaway cases for a review. Not for merging."""
import json, os, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[2]
TREES = dict(main="e4b2d01583b283ab41b88f80e0455423a1857df0", before="e71ec4d3b6dc34ddd9ee2f232cc84d29cf4ce137")


def test_cases(tmp_path):
    w = tmp_path / "w.py"; w.write_text((ROOT / "policyengine_uk/tests/zz_q1_worker.py").read_text())
    jobs = {}
    for t, sha in dict(head=None, **TREES).items():
        d = ROOT
        if sha:
            d = tmp_path / t
            subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", sha], cwd=ROOT, check=True)
            subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(d), sha], cwd=ROOT, check=True)
        jobs[t] = subprocess.Popen([sys.executable, str(w), str(tmp_path / (t + ".json"))], cwd=d, env=dict(os.environ, PYTHONPATH=str(d)), stderr=subprocess.PIPE, text=True)
    r = {}
    for t, j in jobs.items():
        e = j.communicate()[1]
        r[t] = json.load(open(tmp_path / (t + ".json"))) if j.returncode == 0 else {"ERR": e[-600:]}
    L = [str(x) for x in r.values() if "ERR" in x]
    for k in r["head"]:
        h, m, b = (r[t].get(k) for t in ("head", "main", "before"))
        L.append(f"{k} | " + (f"same {h}" if h == m else f"HEAD {h} MAIN {m}") + (f" BEFORE {b}" if k[0] == "T" else ""))
    pytest.fail("\n".join(x[:395] for x in L[int(os.environ.get('ZZ_FROM', 0)):]), pytrace=False)
