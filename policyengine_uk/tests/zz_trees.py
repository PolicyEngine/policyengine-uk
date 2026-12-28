"""Run one script on main, the change and the repaired change, side by side."""
import json, os, subprocess, sys
from pathlib import Path

MAIN = "79a448f351230d814cdda590aab320f93b6bdfc5"
HEAD = "9caf644809e2e82657fdbd51bb67a3fbaa2ad7a0"


def run_trees(script, tmp_path, args=(), trees=("main", "head", "new")):
    here = Path(__file__).resolve().parent
    root = here.parents[1]
    procs = {}
    for name in trees:
        tree = root
        if name != "new":
            sha = {"main": MAIN, "head": HEAD}[name]
            tree = tmp_path / name
            subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", sha], check=True, cwd=root)
            subprocess.run(["git", "worktree", "add", "-q", "--detach", str(tree), sha], check=True, cwd=root)
        out = tmp_path / f"{name}.json"
        procs[name] = out, subprocess.Popen(
            [sys.executable, str(here / script), str(out), *args], cwd=tree,
            env={**os.environ, "PYTHONPATH": str(tree)}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    result = {}
    for name, (out, p) in procs.items():
        log = p.communicate()[0]
        if p.returncode:
            raise SystemExit(f"{name}: {log[-3000:]}")
        result[name] = json.loads(out.read_text())
    return result
