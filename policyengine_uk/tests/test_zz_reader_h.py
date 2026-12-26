import importlib.util, shutil, subprocess, sys, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pytest
ROOT = Path(__file__).resolve().parents[2]

def test_table(tmp_path):
    old = tmp_path / "main"; old.mkdir()
    shutil.copytree(ROOT / "policyengine_uk", old / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__", "*.h5"))
    for f in (ROOT / "zz_main").rglob("*"):
        if f.is_file(): shutil.copy(f, old / f.relative_to(ROOT / "zz_main"))
    g = old / "policyengine_uk"
    (g / "variables/gov/social_security_scotland/carers_allowance_supplement.py").unlink()
    (g / "variables/gov/dwp/legacy_means_test_uncounted_benefit_income_tax.py").unlink()
    shutil.rmtree(g / "parameters/gov/social_security_scotland/carers_allowance_supplement")
    new = tmp_path / "new"; new.mkdir(); os.symlink(ROOT / "policyengine_uk", new / "policyengine_uk")
    shutil.copy(ROOT / "zz_reader_worker.py", tmp_path / "w.py")
    jobs = [(s, y, "detail") for y in (2025, 2022) for s in ("main", "new")]
    def go(j):
        s, y, m = j; o = tmp_path / f"{s}{y}{m}.npz"
        r = subprocess.run([sys.executable, "-W", "ignore", str(tmp_path / "w.py"), str(tmp_path / s), str(y), str(o), m], capture_output=True, text=True, cwd=tmp_path)
        return j, r.returncode, r.stderr[-300:].replace("\n", " / ")
    L = []
    with ThreadPoolExecutor(4) as ex:
        for j, rc, e in ex.map(go, jobs):
            if rc: L.append(f"CRASH {j} {e}")
    sys.path.insert(0, str(ROOT))
    ld = lambda s, y, m: np.load(tmp_path / f"{s}{y}{m}.npz", allow_pickle=False)
    src = (ROOT / "zz_reader_worker.py").read_text()
    def draw(y, n, seed):
        ns = {"__name__": "x"}; code = src.split("def situation")[0].split("NEW =")[1].split("\n", 2)[2]
        exec("import random\nyear=%d\n" % y + code, ns); return ns["homes"](n, seed)
    import textwrap
    for y in (2025, 2022):
        for s_ in ("main", "new"):
            try: L += [w for x in ld(s_, y, "detail")["d"] for w in textwrap.wrap(f"{s_} {y}: {x}", 390)]
            except Exception as e: L.append(str(e)[:200])
    pytest.fail("\n".join(L), pytrace=False)
