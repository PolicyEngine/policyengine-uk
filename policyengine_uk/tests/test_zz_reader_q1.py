import base64, json, os, shutil, subprocess, sys, zlib
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent; ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

def run(root, out, flag):
    r = subprocess.run([sys.executable, str(HERE / "zz_q1_worker.py"), str(out), flag], cwd=root, env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-3000:]
    d = json.load(open(out)); assert d.pop("where").startswith(str(root)); return d

def pack(o):
    s = base64.b85encode(zlib.compress(json.dumps(o, separators=(",", ":")).encode(), 9)).decode()
    return "\n".join("#" + s[i:i + 380] for i in range(0, len(s), 380))

def test_join(tmp_path):
    here = run(ROOT, tmp_path / "a.json", "1"); t = tmp_path / "main"
    shutil.copytree(ROOT / "policyengine_uk", t / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
    for p, c in json.load(open(HERE / "zz_q1_overlay.json")).items():
        (t / p).unlink() if c is None else (t / p).write_text(c)
    m = run(t, tmp_path / "b.json", "0")
    eff = {k: {q: {i: round(x - z, 2) for i, (x, z) in enumerate(zip(here[k][q], m[k][q])) if abs(x - z) > .005} for q in m[k]} for k in m}
    prem = {k: here[k]["council_tax_reduction_premiums"] for k in here}
    base = {k: here[k]["pension_age_severe_disability_premium"] for k in here}
    pytest.fail("EFFECT\n" + pack([eff, prem, base]))
