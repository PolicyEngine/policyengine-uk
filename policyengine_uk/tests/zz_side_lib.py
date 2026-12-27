"""Throwaway: run made-up homes on this tree and on main, side by side."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

BASE = "6c0385914294ec17b1383a657db6980a1acd464f"
ROOT = Path(__file__).resolve().parents[2]
def main_tree(BASE=BASE):
    import fcntl
    where = Path(tempfile.gettempdir()) / ("tree-" + BASE[:10])
    with open(str(where) + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (where / "policyengine_uk").exists():
            subprocess.run(["git", "fetch", "--depth", "1", "origin", BASE], cwd=ROOT, check=True)
            subprocess.run(["git", "worktree", "add", "--detach", str(where), BASE], cwd=ROOT, check=True)
    return where


def run(tree, worker, payload):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "worker.py").write_text(worker)
        (d / "in.json").write_text(json.dumps(payload))
        r = subprocess.run([sys.executable, str(d / "worker.py"), str(d / "in.json"), str(d / "out.json"), str(tree)],
            cwd=d, env={**os.environ, "PYTHONPATH": str(tree)}, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        return json.loads((d / "out.json").read_text())
