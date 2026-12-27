"""Throwaway comparison of drawn homes on two versions. Ends in a planned failure that prints the results."""
import base64, lzma, os, pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest

HERE = Path(__file__).parent / "zz_r1"


def same(a, b):
    return (a == b) | ((a != a) & (b != b))


def test_numbers(tmp_path):
    import json
    root = Path(__file__).parents[2]
    spec = json.loads(lzma.decompress((HERE / "spec.xz").read_bytes()))
    for v in ("main", "branch"):
        shutil.copytree(root / "policyengine_uk", tmp_path / v / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for f in (HERE / "branch").rglob("*.py"):
        t = tmp_path / "branch" / f.relative_to(HERE / "branch")
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, t)
    N = 8

    def run(a):
        v, c = a
        d = tmp_path / v
        one = d / f"run{c}.py"
        shutil.copy(HERE / "run.py", one)
        r = subprocess.run([sys.executable, str(one), v, str(c), str(N), str(d / f"o{c}"), str(HERE)], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0 and str(d) in r.stdout, r.stderr[-1500:]
        return v, pickle.load(open(d / f"o{c}", "rb"))

    res = {"main": {}, "branch": {}}
    with ThreadPoolExecutor(4) as pool:
        for v, r in pool.map(run, [(v, c) for c in range(N) for v in res]):
            res[v].update(r)
    out = {"main": {}, "branch": {}, "all": {}}
    for q, m in res["main"].items():
        b = res["branch"].get(q)
        if spec[q]["names"] == "ALL":
            if isinstance(m, str) or isinstance(b, str):
                out["all"][q] = (m if isinstance(m, str) else "ok", b if isinstance(b, str) else "ok")
                continue
            d = {}
            for x in sorted(set(m) | set(b)):
                p, h = m.get(x), b.get(x)
                if isinstance(p, str) or isinstance(h, str) or p is None or h is None:
                    if str(p) != str(h):
                        d[x] = (str(p)[:200], str(h)[:200])
                    continue
                i = np.flatnonzero(~same(p, h))
                if len(i):
                    d[x] = (len(p), i, p[i], h[i])
            out["all"][q] = (len(m), d)
            continue
        out["main"][q] = m
        if b is None:
            continue
        if isinstance(b, str) or isinstance(m, str):
            out["branch"][q] = b
            continue
        d = {}
        for x, h in b.items():
            p = m[x]
            if isinstance(p, str) or isinstance(h, str):
                d[x] = h
                continue
            i = np.flatnonzero(~same(p, h))
            if len(i):
                d[x] = (i, h[i])
        out["branch"][q] = d
    raw = base64.b64encode(lzma.compress(pickle.dumps(out), preset=6)).decode()
    w = max(24000, len(raw) // 55 + 1)
    parts = [raw[i : i + w] for i in range(0, len(raw), w)]
    pytest.fail("\n".join([f"DATA {len(raw)} {len(parts)}"] + [f"D{i:03d} {s}" for i, s in enumerate(parts)]))
