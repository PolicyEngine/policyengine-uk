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
    tracemalloc.start(6)
def now():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * 4096 / 1e6
import policyengine_uk.utils.current_law as cl
import policyengine_uk.utils.shared_calculations as sc
import traceback
seen = {}
_orig = cl.InputSnapshot
_built = cl.built_inputs
def built(simulation):
    seen["built"] = seen.get("built", 0) + 1
    if seen["built"] <= 3:
        now = cl._inputs(simulation); before = _built(simulation)
        ch = [k for k in now if k not in before or not np.array_equal(now[k], before[k])]
        print("WHY built", simulation.branch_name, "rows", simulation._built_inputs.rows is not None, "changed", len(ch), [str(k) for k in ch[:6]], "gone", len(before.keys() - now.keys()), [str(k) for k in list(before.keys() - now.keys())[:4]], flush=True)
    return _built(simulation)
cl.built_inputs = built
_f = sc.forget_shared_calculations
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
row("reform built"); print("WHY differ after build", getattr(sim, "_inputs_may_differ", None), getattr(base, "_inputs_may_differ", None), flush=True)
if trace:
    first = tracemalloc.take_snapshot()
b = float(sim.calculate("gov_balance", 2029).sum())
row("reform balance"); print("WHY calls", seen, "differ", getattr(sim, "_inputs_may_differ", None), flush=True)
print("ROW result", round(a), round(b), flush=True)
if trace:
    last = tracemalloc.take_snapshot()
    for x in last.compare_to(first, "traceback")[:14]:
        print("TOP", round(x.size_diff / 1e6), "MB", x.count_diff, " < ".join(f"{f.filename.split('site-packages/')[-1].split('policyengine-uk/')[-1]}:{f.lineno}" for f in reversed(list(x.traceback))), flush=True)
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
    lines = [x for x in done.stdout.splitlines() if x.startswith(("ROW", "TOP", "WHY"))]
    pytest.fail("\n".join([mode, *lines, done.stderr[-600:]]))
