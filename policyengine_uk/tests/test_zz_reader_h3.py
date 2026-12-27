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
    return job, r.returncode, r.stdout, r.stderr[-1500:]


def test_table():
    copies("extra.py.txt")
    f = Path("policyengine_uk/variables/gov/dfe/targeted_childcare_entitlement/targeted_childcare_eligible_child.py")
    shutil.copytree(T / "head", T / "trial")
    s = (T / "trial" / f).read_text()
    old = "assumed = (person(\"age\", period) < 4) & person.benunit.any(adopter)"
    assert old in s
    (T / "trial" / f).write_text(s.replace(old, "placed = person(\"is_placed_for_adoption\", period)\n        " + old + " & (placed | ~person.benunit.any(placed))"))
    jobs = [("main", "x"), ("head", "x"), ("trial", "x")]
    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(run, jobs))
    bad = [d for d in done if d[1]]
    if bad:
        pytest.fail(f"{len(bad)} bad: {bad[0]}")
    rows = zip(*[d[2].splitlines() for d in done])
    pytest.fail("\n".join(f"C {x} || head {y.split(': ', 1)[-1]} || trial {z.split(': ', 1)[-1]}" for x, y, z in rows))
