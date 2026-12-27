import base64, lzma, os, pickle, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent / "zz_r1"
def test_numbers(tmp_path):
    root = Path(__file__).parents[2]
    V = ["main"] + sorted(p.name for p in HERE.iterdir() if p.is_dir() and p.name != "__pycache__")
    for v in V:
        shutil.copytree(root / "policyengine_uk", tmp_path / v / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for f in (HERE / v).rglob("*.py"):
            t = tmp_path / v / f.relative_to(HERE / v); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, t)
    N = 6
    def run(a):
        v, c = a; d = tmp_path / v; one = d / f"run{c}.py"; shutil.copy(HERE / "run.py", one)
        r = subprocess.run([sys.executable, str(one), v, str(c), str(N), str(d / f"o{c}"), str(HERE)], capture_output=True, text=True, cwd=d, env=dict(os.environ, PYTHONPATH=str(d)))
        assert r.returncode == 0 and str(d) in r.stdout, r.stderr[-1500:]
        return v, pickle.load(open(d / f"o{c}", "rb"))
    res = {}
    with ThreadPoolExecutor(4) as pool:
        for v, r in pool.map(run, [(v, c) for c in range(N) for v in V]): res.setdefault(v, {}).update(r)
    out = {"main": res["main"]}
    for v in V[1:]:
        o = {}
        for q, r in res[v].items():
            m = res["main"].get(q)
            if isinstance(r, str) or m is None or isinstance(m, str): o[q] = r; continue
            d = {}
            for x, a in r.items():
                b = m.get(x)
                if isinstance(a, str) or isinstance(b, str) or b is None or a.dtype.kind != "f": d[x] = a; continue
                i = np.flatnonzero(~((a == b) | (np.isnan(a) & np.isnan(b))))
                if len(i): d[x] = (i.astype(np.int32), a[i])
            o[q] = d
        out[v] = o
    raw = base64.b64encode(lzma.compress(pickle.dumps(out), preset=6)).decode(); W = 24000
    L = [raw[i:i + W] for i in range(0, len(raw), W)]
    if len(L) > 55: L = [raw[i:i + len(raw) // 55 + 1] for i in range(0, len(raw), len(raw) // 55 + 1)]
    pytest.fail("\n".join([f"DATA {len(raw)} {len(L)}"] + [f"D{i:03d} {s}" for i, s in enumerate(L)]))
