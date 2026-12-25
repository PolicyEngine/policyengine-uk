"""Throwaway: the 23 joined changes together against each one alone. Not for merging."""

import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent / "bundle"
PLAN = json.loads((HERE / "plan.json").read_text())
BASE = json.loads((HERE / "base_files.json").read_text())
PACKAGE = HERE.parent.parent


def tree(root, variant):
    """The package with only the changes in ``variant``; the others' files as on the base."""
    keep = set(BASE) if variant == "joint" else set()
    if variant.startswith("only:"):
        keep = set(variant[5:].split("+"))
    if variant.startswith("but:"):
        keep = set(BASE) - set(variant[4:].split("+"))
    keep |= set(PLAN.get("root", []))  # what the reform can't run without
    where = root / variant.replace(":", "_").replace("+", "_")
    shutil.copytree(PACKAGE, where / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"), copy_function=shutil.copy2)
    for change, files in BASE.items():
        if change in keep:
            continue
        for path, text in files.items():
            target = where / path
            target.unlink()
            if text is not None:
                target.write_text(text)
    return where


def test_joined(tmp_path):
    start, lines = time.time(), []

    def run(job):
        variant, reform, years, count = job
        where = tree(tmp_path / reform, variant)
        out = where / "out.npz"
        done = subprocess.run(
            [sys.executable, str(HERE / "worker.py"), str(out), years, str(count), reform, str(HERE)],
            capture_output=True, text=True, cwd=where, timeout=1000,
            env={**os.environ, "PYTHONPATH": str(where), "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1"},
        )
        if done.returncode:
            return job, None, done.stderr[-900:].replace("\n", " / ")
        assert str(where) in done.stdout, done.stdout
        return job, dict(np.load(out)), done.stdout.strip()[:330]

    jobs = [(v, r, y, c) for r, y, c, vs in PLAN["runs"] for v in vs]
    with ThreadPoolExecutor(PLAN.get("workers", 4)) as pool:
        done = list(pool.map(run, jobs))
    results = {}
    for (variant, reform, years, count), values, note in done:
        if values is None or variant in ("base", "joint"):
            lines.append(f"{reform} {variant}: {note}")
        results[reform, variant] = values
    exec((HERE / "report.py").read_text(), {"results": results, "lines": lines, "PLAN": PLAN, "np": np})
    lines.append(f"{len(jobs)} runs in {time.time() - start:.0f} s")
    print("\n".join(str(x)[:398] for x in lines))
    raise AssertionError("tables above")
