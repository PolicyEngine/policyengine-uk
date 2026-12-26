"""Throwaway reading aid: main's simulation.py against the changed one, in turn, on one machine."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = '''
import json, sys, time
import numpy as np
t=time.perf_counter(); import policyengine_uk; from policyengine_uk import Simulation
imp=time.perf_counter()-t
def sit(n, buy):
    return {"people":{f"p{i}":{"age":{2026:40},"employment_income":{2026:1000*(i%90)}} for i in range(n)},
     "benunits":{f"b{i}":{"members":[f"p{i}"]} for i in range(n)},
     "households":{f"h{i}":{"members":[f"p{i}"],"region":{2026:"LONDON"},"rent":{2026:5000},
        **({"additional_residential_property_purchased":{2026:300000}} if buy else {})} for i in range(n)}}
Simulation(situation=sit(1,False)).calculate("household_net_income",2026)
out={}
for label,n,buy,reps in (("one home",1,False,6),("one buyer",1,True,6),("2000 homes",2000,False,2),("2000 buyers",2000,True,2)):
    b=c=0
    for _ in range(reps):
        s=sit(n,buy); t=time.perf_counter(); x=Simulation(situation=s); b+=time.perf_counter()-t
        t=time.perf_counter()
        for y in (2025,2026,2027,2028): x.calculate("household_net_income",y)
        c+=time.perf_counter()-t
    out[label]=[round(b/reps,3),round(c/reps,3)]
out["file"]=policyengine_uk.__file__
print("TT"+json.dumps(out))
'''


def test_timing(tmp_path):
    root = Path(__file__).parents[2]
    old = tmp_path / "old"
    shutil.copytree(root / "policyengine_uk", old / "policyengine_uk")
    for extra in ("pyproject.toml", "changelog.d"):
        if (root / extra).is_file():
            shutil.copy(root / extra, old / extra)
    shutil.copy(Path(__file__).parent / "zz_main_simulation.txt", old / "policyengine_uk" / "simulation.py")
    script = tmp_path / "t.py"
    script.write_text(SCRIPT)
    lines = []
    for turn in range(10):
        which = "main" if turn % 4 in (0, 3) else "change"
        env = {**os.environ, "PYTHONPATH": str(old if which == "main" else root)}
        r = subprocess.run([sys.executable, str(script)], env=env, cwd=tmp_path, capture_output=True, text=True)
        got = [x[2:] for x in r.stdout.splitlines() if x.startswith("TT")]
        lines.append(f"ZT {which} {got[0] if got else r.stderr[-300:]}")
    pytest.fail("\n" + "\n".join(lines), pytrace=False)
