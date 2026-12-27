"""Throwaway: counts awards away from the law on main and with the change."""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "zz_h3_main"
T = Path("/tmp/h3")


def copies(script):
    for side in ("head", "main"):
        d = T / side
        shutil.copytree(ROOT / "policyengine_uk", d / "policyengine_uk", ignore=shutil.ignore_patterns("__pycache__", "tests", "*.h5"))
        shutil.copy(RUN / script, d / "runner.py")
    for f in RUN.rglob("*.py.txt"):
        shutil.copy(f, T / "main" / str(f.relative_to(RUN))[:-4])
    for f in (RUN / "new.txt").read_text().split():
        (T / "main" / f).unlink()


def run(job):
    side, *args = job
    e = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST")}
    r = subprocess.run([sys.executable, "runner.py", side, *map(str, args)], cwd=T / side, env=e, capture_output=True, text=True)
    return job, r.returncode, r.stdout[-300:], r.stderr[-1500:]


def test_table():
    copies("nominee.py.txt")
    jobs = [("head", "law", y) for y in range(2015, 2031)] + [(s, s, y) for y in range(2015, 2031) for s in ("main", "head")]
    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(run, jobs))
    bad = [d for d in done if d[1]]
    if bad:
        pytest.fail(f"{len(bad)} bad: {bad[0]}")
    r = subprocess.run([sys.executable, "runner.py", "count", "2015"], cwd=T / "head", capture_output=True, text=True)
    pytest.fail(r.stdout + r.stderr[-1500:])
