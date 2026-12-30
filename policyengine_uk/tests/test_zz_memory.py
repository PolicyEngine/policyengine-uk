"""Prints the memory of a current-law run and a reform on made-up homes."""

import subprocess
import sys

import pytest

CODE = r"""
import gc, resource, sys, threading, time, tracemalloc, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from policyengine_uk import Microsimulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import extend_single_year_dataset
from policyengine_uk.system import system
rng = np.random.default_rng(3382)
n = int(sys.argv[1])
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
skip = ("weight", "rate", "share", "draw", "index", "age", "year", "week", "hour", "date", "count", "id")
for name, v in system.variables.items():
    if v.entity.key == "person" and v.value_type is float and v.is_input_variable() and name not in person and not any(x in name for x in skip):
        person[name] = 0.0012345
print("ROW columns", person.shape[1], flush=True)
benunit = pd.DataFrame({"benunit_id": ids})
regions = np.array(["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
household = pd.DataFrame({"household_id": ids, "household_weight": 1000.0,
    "region": regions[rng.integers(0, 5, n)], "tenure_type": np.where(rng.random(n) < 0.4, "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"),
    "council_tax": 1800.0, "rent": np.where(rng.random(n) < 0.4, 6000.0, 0.0)})
data = extend_single_year_dataset(UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2026), system.parameters)

trace = sys.argv[2] == "trace"
if trace:
    tracemalloc.start(12)
def now():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * 4096 / 1e6

import policyengine_uk.utils.capital_gains as cg
import policyengine_uk.simulation as simmod
import importlib
uc = importlib.import_module("policyengine_uk.variables.gov.dwp.universal_credit.deductions.uc_award_carries_deductions")
def wrap(module, name):
    old = getattr(module, name)
    def new(*a, **k):
        x = now(); out = old(*a, **k)
        tag = getattr(a[0], "branch_name", "") if a else ""
        print("STEP", name, tag, a[1] if len(a) > 1 and isinstance(a[1], str) else "", round(x), "->", round(now()), flush=True)
        return out
    setattr(module, name, new)
wrap(cg, "measure_mtr")
if hasattr(uc, "current_law_at_inputs"):
    import policyengine_uk.utils.current_law as cl
    for x in ("_inputs", "built_inputs"):
        if hasattr(cl, x): wrap(cl, x)
from contextlib import contextmanager
old_subset = uc.household_subset
@contextmanager
def subset(*a, **k):
    x = now()
    with old_subset(*a, **k) as h:
        print("STEP subset in", round(x), "->", round(now()), flush=True)
        yield h
        print("STEP subset worked", round(now()), flush=True)
    print("STEP subset out", round(now()), flush=True)
uc.household_subset = subset
Old = simmod.Simulation.__init__
def init(self, *a, **k):
    x = now(); Old(self, *a, **k); print("STEP init", type(self).__name__, round(x), "->", round(now()), flush=True)
simmod.Simulation.__init__ = init
start = time.perf_counter()
def row(name):
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3
    print("ROW", name, "now", round(now()), "peak", round(peak), "s", round(time.perf_counter() - start), flush=True)
row("data")
base = Microsimulation(dataset=data)
row("base built")
a = float(base.calculate("gov_balance", 2029).sum())
row("base balance")
REFORM = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2015-01-01.2100-12-31": 0.21}}
sim = Microsimulation(dataset=data, reform=REFORM)
row("reform built")
if trace:
    first = tracemalloc.take_snapshot()
b = float(sim.calculate("gov_balance", 2029).sum())
row("reform balance")
print("ROW collected", gc.collect(), flush=True)
row("after gc")
print("ROW result", round(a), round(b), flush=True)
if trace:
    last = tracemalloc.take_snapshot()
    total = {}
    for x in last.compare_to(first, "traceback"):
        frames = [f"{f.filename.split('site-packages/')[-1].split('policyengine-uk/')[-1]}:{f.lineno}" for f in reversed(list(x.traceback))]
        own = [f for f in frames if "policyengine_uk/" in f and "simulation.py" not in f][:2]
        key = frames[0] + " < " + " < ".join(own)
        total[key] = total.get(key, 0) + x.size_diff
    for key, size in sorted(total.items(), key=lambda x: -x[1])[:16]:
        print("TOP", round(size / 1e6, 1), "MB", key, flush=True)
"""


@pytest.mark.parametrize("mode", ["plain"])
def test_memory(tmp_path, mode):
    script = tmp_path / "run.py"
    script.write_text(CODE)
    done = subprocess.run(
        [sys.executable, str(script), "12000" if mode == "plain" else "4000", mode],
        capture_output=True,
        text=True,
    )
    lines = [x for x in done.stdout.splitlines() if x.startswith(("ROW", "TOP", "STEP"))]
    pytest.fail("\n".join([mode, *lines, done.stderr[-600:]]))
