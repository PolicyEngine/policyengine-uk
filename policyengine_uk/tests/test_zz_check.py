import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "b49a44cd079000f66010beeeac4ea002acbd5a3c"
HERE = Path(__file__).parent


def test_check(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_check as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    src = (HERE / "zz_check.py").read_text()
    (tmp_path / "zz_check.py").write_text(src)
    new = HERE.parents[1]
    env = lambda tree, seed: {**os.environ, "PYTHONPATH": str(tree), "SEED": str(seed)}
    L = []
    alltc = ("working_tax_credit", "child_tax_credit")
    for seed in (40417,):
        os.environ["SEED"] = str(seed)
        jobs = {}
        for mode, tree in (("base", old), ("on", new), ("ent", old)):
            jobs[mode] = subprocess.Popen([sys.executable, "zz_check.py", mode, f"{mode}.json"], env=env(tree, seed), cwd=tmp_path, stderr=open(tmp_path / f"{mode}.err", "w"))
        for mode, j in jobs.items():
            assert j.wait() == 0, mode + (tmp_path / f"{mode}.err").read_text()[-1500:]
        R = {m: json.load(open(tmp_path / f"{m}.json")) for m in jobs}
        hs = z.draw()
        for n, h in enumerate(hs):
            n = str(n)
            if all(f["plain"] for f in h["fams"]):
                continue
            d = {v: [round(R[m]["home"][n][v], 2) for m in ("base", "on", "ent")] for v in z.OUT if abs(R["on"]["home"][n][v] - R["ent"]["home"][n][v]) > 0.02}
            if d:
                L.append(f"NE {n} {h} {d}")
    print("CHECK\n" + "\n".join(L[:84]))
    pytest.fail("see the captured output", pytrace=False)


