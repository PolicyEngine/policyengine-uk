import base64
import json
import os
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

V = "f1a92af3a8bdc2016c501cc31312a98b7ca03898"
HERE = Path(__file__).parent


def test_homes(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_homes.py"
    script.write_text((HERE / "zz_homes.py").read_text())
    jobs = []
    for mode, tree in (("base", old), ("off", HERE.parents[1]), ("on", HERE.parents[1])):
        out = tmp_path / f"{mode}.json"
        jobs.append(subprocess.Popen([sys.executable, str(script), mode, str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, stderr=subprocess.PIPE, text=True))
    for j in jobs:
        err = j.communicate()[1]
        assert j.returncode == 0, err[-1500:]
    base, off, on = (json.load(open(tmp_path / f"{m}.json")) for m in ("base", "off", "on"))
    files = [m.pop("_file")[-60:] for m in (base, off, on)]
    moved = [n for n in base if off[n] != base[n]]
    data = json.dumps(dict(files=files, moved=moved, base={n: {k: round(x, 3) for k, x in v.items() if x} for n, v in base.items()}, on={n: {k: round(x, 3) for k, x in v.items() if x != base[n][k]} for n, v in on.items()}), separators=(",", ":"))
    text = base64.b64encode(zlib.compress(data.encode(), 9)).decode()
    rows = [f"files {files}", f"entries left out: {len(moved)} of {len(base)} homes differ from base, exactly", f"DATA {len(text)}"]
    rows += ["#" + text[i : i + 390] for i in range(0, len(text), 390)] + ["#END"]
    pytest.fail("\n".join(rows), pytrace=False)
