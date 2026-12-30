"""Times both versions on one machine, in turns."""
import os
import subprocess
import sys

import pytest

BASE = "264d4840a37136826c876943f6cc86e765aadb56"
CODE = '''
import time, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from policyengine_uk import Microsimulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
rng = np.random.default_rng(3382)
n = 12000
ids = np.arange(n)
kinds = rng.random(n)
rows = []
for h in ids:
    couple = kinds[h] < 0.6
    ages = [int(rng.integers(20, 85))]
    if couple:
        ages.append(max(18, ages[0] + int(rng.integers(-5, 6))))
    kids = int(rng.integers(0, 4)) if ages[0] < 50 and rng.random() < 0.5 else 0
    for k, a in enumerate(ages + [int(x) for x in rng.integers(0, 16, kids)]):
        adult = k < len(ages)
        rows.append((h, a,
            float(rng.integers(8000, 60000)) if adult and a < 66 and rng.random() < 0.6 else 0.0,
            float(rng.integers(4000, 20000)) if adult and a >= 66 else 0.0,
            40.0 if adult and rng.random() < 0.05 else 0.0,
            bool(adult and rng.random() < 0.12)))
p = pd.DataFrame(rows, columns=["h", "age", "employment_income", "private_pension_income", "care_hours", "is_disabled_for_benefits"])
person = pd.DataFrame({"person_id": np.arange(len(p)), "person_benunit_id": p.h, "person_household_id": p.h})
for c in p.columns[1:]:
    person[c] = p[c].values
benunit = pd.DataFrame({"benunit_id": ids})
regions = np.array(["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
household = pd.DataFrame({"household_id": ids, "household_weight": 1000.0,
    "region": regions[rng.integers(0, 5, n)], "tenure_type": np.where(rng.random(n) < 0.4, "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"),
    "council_tax": 1800.0, "rent": np.where(rng.random(n) < 0.4, 6000.0, 0.0)})
data = extend_single_year_dataset(UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2026), system.parameters)
sim = Microsimulation(dataset=data)
start = time.perf_counter()
total = float(sim.calculate("household_net_income", 2026).sum())
print("ROW", round(time.perf_counter() - start, 2), round(total))
'''


def test_speed(tmp_path):
    root = os.getcwd()
    old = str(tmp_path / "old")
    subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", BASE], check=True)
    subprocess.run(["git", "worktree", "add", "-q", "--detach", old, BASE], check=True)
    script = tmp_path / "run.py"
    script.write_text(CODE)
    out = []
    for turn in range(3):
        for name, where in (("main", old), ("change", root)):
            done = subprocess.run([sys.executable, str(script)], cwd=str(tmp_path),
                env={**os.environ, "PYTHONPATH": where}, capture_output=True, text=True)
            line = [x for x in done.stdout.splitlines() if x.startswith("ROW")]
            out.append((name, *(line or [done.stderr[-700:]])))
            print("SPEED", turn, *out[-1])
    pytest.fail("printed on purpose")
