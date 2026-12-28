"""Prints main and the change for the homes under Known limits. Fails on purpose."""
import json, os, subprocess, sys
from pathlib import Path
import pytest
H = Path(__file__).parent; MAIN = "382c7826fe0f1920923489c96332cdee66cb1379"
def test_limits(tmp_path):
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tmp_path / "main"), MAIN], check=True)
    jobs = {v: subprocess.Popen([sys.executable, str(H / "zz_limits.py"), str(tmp_path / f"{v}.json")], env={**os.environ, "PYTHONPATH": str(p)}, cwd=tmp_path, stderr=subprocess.PIPE) for v, p in (("main", tmp_path / "main"), ("new", H.parents[1]))}
    for v, p in (("main", tmp_path / "main"), ("new", H.parents[1])):
        jobs[v + "all"] = subprocess.Popen([sys.executable, str(H / "zz_limits.py"), str(tmp_path / f"{v}all.json"), "all"], env={**os.environ, "PYTHONPATH": str(p)}, cwd=tmp_path, stderr=subprocess.PIPE)
    for v, p in jobs.items():
        e = p.communicate()[1]; assert p.returncode == 0, (v, e.decode()[-1500:])
    a, b = (json.loads((tmp_path / f"{v}.json").read_text()) for v in ("main", "new")); assert "/main/" in a["where"] and "/main/" not in b["where"]
    lines = []
    for k, (law, new, ent) in b["res"].items():
        old = a["res"][k][1]; w = "FURTHER" if abs(new[1] - law) > abs(old[1] - law) + .5 else ""
        lines.append(f"{k}: law {law} main {old} new {new} {w} | " + "; ".join(f"{lab} {r}{'' if r[1] == law else ' NOT LAW'}" for lab, r in ent))
    x, y = (json.loads((tmp_path / f"{v}all.json").read_text()) for v in ("main", "new"))
    moved = sorted({k.split("@")[0] for k in x if k in y and x[k] != y[k]})
    lines.append(f"yearly variables compared {len({k.split('@')[0] for k in x})}, only new: {sorted({k.split('@')[0] for k in y if k not in x})}")
    t = " ".join(moved); lines += [t[i:i + 380] for i in range(0, len(t), 380)]
    lines.append("errors that differ " + " ".join(sorted(k for k in y if isinstance(y[k], str) and x.get(k) != y[k]))[:300])
    pytest.fail("\n".join(lines), pytrace=False)
