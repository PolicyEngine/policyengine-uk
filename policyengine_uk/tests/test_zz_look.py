import json, os, subprocess, sys
from pathlib import Path
import pytest
V = "f1a92af3a8bdc2016c501cc31312a98b7ca03898"
HERE = Path(__file__).parent
def test_look(tmp_path):
    old = tmp_path / "old"; old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    for n in ("zz_look.py", "zz_homes.py"):
        (tmp_path / n).write_text((HERE / n).read_text())
    R = {}
    for m, tree in (("old", old), ("new", HERE.parents[1])):
        r = subprocess.run([sys.executable, str(tmp_path / "zz_look.py"), m, str(tmp_path / (m + ".json"))], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
        R[m] = json.load(open(tmp_path / (m + ".json")))
    L = [x + "  ||  " + y.split("] ")[-1] for x, y in zip(R["old"], R["new"]) if x != y or not x.startswith("CAR")] + R["new"][len(R["old"]):]
    pytest.fail("\n".join(L), pytrace=False)
