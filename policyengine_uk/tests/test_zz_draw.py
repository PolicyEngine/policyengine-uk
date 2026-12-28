import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "27a6b0f8ffd5ffb303eaf8357c525e35ccaa5865"
HERE = Path(__file__).parent


def test_draw(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_draw as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_draw.py"
    script.write_text((HERE / "zz_draw.py").read_text())
    jobs = []
    for mode, tree in (("base", old), ("off", HERE.parents[1]), ("on", HERE.parents[1]), ("rep", old)):
        out = tmp_path / f"{mode}.json"
        jobs.append(subprocess.Popen([sys.executable, str(script), mode, str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, stderr=subprocess.PIPE, text=True))
    for j in jobs:
        err = j.communicate()[1]
        assert j.returncode == 0, err[-1500:]
    base, off, on, rep = (json.load(open(tmp_path / f"{m}.json")) for m in ("base", "off", "on", "rep"))
    L = [f"base {base.pop('_file')[-36:]} on {on.pop('_file')[-36:]}"]
    off.pop("_file"), rep.pop("_file")
    hs = z.homes()
    L.append(f"{len(hs)} homes; switch off: {sum(off[n] != base[n] for n in base)} differ from base (exact)")
    plain = [n for n in base if hs[int(n)]["kind"] == "N"]
    L.append(f"switch on, no facts: {sum(on[n] != base[n] for n in plain)} of {len(plain)} differ (exact)")
    kin = [n for n in base if n not in plain]
    laws = {n: z.law(hs[int(n)]) for n in kin}
    said = {n: z.law(hs[int(n)], True) for n in kin}
    for v, ks in (("universal_credit", "BD"), ("council_tax_reduction", "ABC")):
        for k in ks:
            ns = [n for n in kin if hs[int(n)]["kind"] == k]
            far = [n for n in ns if abs(on[n][v] - said[n][v]) > 0.06]
            differ = [n for n in ns if abs(on[n][v] - laws[n][v]) > 0.06]
            L.append(f"{k} {v}: {len(ns) - len(far)} of {len(ns)} equal the sum under the limits; {len(differ)} differ from the law: {differ}")
            for n in far[:12]:
                L.append(f"  {n} on{on[n][v]:.2f} said{said[n][v]:.2f} law{laws[n][v]:.2f} " + str(hs[int(n)])[:300])
    pytest.fail("\n".join(L), pytrace=False)
