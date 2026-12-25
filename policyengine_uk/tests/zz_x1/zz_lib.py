"""Throwaway helpers for one reading: run the same homes in this commit and in a copy with the old files."""
import os, pickle, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
PKG = HERE.parents[1]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]


def old_tree(tmp):
    root = Path(tmp) / "old"
    shutil.copytree(PKG, root / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__", "*.h5"))
    base = HERE / "base"
    for f in base.rglob("*"):
        if f.is_file():
            to = root / f.relative_to(base)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, to)
    gone = HERE / "added.txt"
    if gone.exists():
        for line in gone.read_text().split():
            (root / line).unlink()
    return root


def run_all(jobs, parts=4, new_only=False):
    """jobs: key -> dict(homes, year, vars, reform). Returns (old, new)."""
    tmp = tempfile.mkdtemp()
    trees = {"new": PKG.parent}
    if not new_only:
        trees["old"] = old_tree(tmp)
    keys = list(jobs)
    todo = []
    for name, tree in trees.items():
        for p in range(parts):
            sub = {k: jobs[k] for k in keys[p::parts]}
            if sub:
                src, dst = f"{tmp}/{p}.in", f"{tmp}/{name}{p}.out"
                pickle.dump(sub, open(src, "wb"))
                todo.append((name, tree, src, dst))

    def go(t):
        name, tree, src, dst = t
        r = subprocess.run([sys.executable, str(HERE / "zz_worker.py"), str(tree), src, dst], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-3000:]
        return name, pickle.load(open(dst, "rb"))

    out = {"new": {}, "old": {}}
    with ThreadPoolExecutor(4) as ex:
        for name, got in ex.map(go, todo):
            out[name].update(got)
    return out["old"], out["new"]


def index(homes):
    """person rows and unit rows of each home."""
    p = u = 0
    rows = []
    for home in homes:
        n = sum(len(x["people"]) for x in home["units"])
        rows.append((range(p, p + n), range(u, u + len(home["units"]))))
        p += n
        u += len(home["units"])
    return rows


def per_home(homes, got, v):
    ent, x = got[v]
    if ent == "household":
        return [[a] for a in x]
    return [[x[i] for i in (r[0] if ent == "person" else r[1])] for r in index(homes)]


def changed(homes, old, new, vs, tol=0.005):
    """home number -> {variable: (old, new)}"""
    out = {}
    for v in vs:
        if v not in old or v not in new:
            continue
        for h, (a, b) in enumerate(zip(per_home(homes, old, v), per_home(homes, new, v))):
            if any((x != y) if isinstance(x, str) else abs(x - y) > tol for x, y in zip(a, b)):
                out.setdefault(h, {})[v] = ([x if isinstance(x, str) else round(float(x), 2) for x in a], [y if isinstance(y, str) else round(float(y), 2) for y in b])
    return out


def pick(rng, *xs):
    return xs[int(rng.integers(len(xs)))]


def money(rng, lo, hi, zero=0.0):
    return 0.0 if rng.random() < zero else round(float(rng.uniform(lo, hi)), 2)


def clean(d):
    return {k: v for k, v in d.items() if k == "age" or v not in (None, 0, 0.0)}
