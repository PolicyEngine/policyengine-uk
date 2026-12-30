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

from policyengine_core.simulations import Simulation as CoreSim
seen = set()
def own(o, depth=0):
    total = 0
    if isinstance(o, np.ndarray):
        root = o if o.base is None or not isinstance(o.base, np.ndarray) else o.base
        if id(root) not in seen:
            seen.add(id(root)); total += root.nbytes
    elif isinstance(o, dict) and depth < 7:
        for v in list(o.values()): total += own(v, depth + 1)
    elif isinstance(o, (list, tuple, set)) and depth < 7 and len(o) < 50000:
        for v in list(o): total += own(v, depth + 1)
    return total
sims = [o for o in gc.get_objects() if isinstance(o, CoreSim)]
from collections import Counter
print("ROW live", len(sims), Counter(s.branch_name for s in sims).most_common(12), flush=True)
def arrays(s):
    out = 0
    for pop in s.populations.values():
        for h in pop._holders.values():
            for st in (h._memory_storage, getattr(h, "_disk_storage", None)):
                if st is not None: out += own(st.__dict__)
    return out
for s in sorted(sims, key=lambda s: (s is not base, s is not sim, s.branch_name)):
    size = arrays(s) / 1e6
    snap = getattr(s, "_built_inputs", None)
    snapsize = own(snap.__dict__) / 1e6 if snap is not None else 0
    rest = {k: round(own(v) / 1e6, 1) for k, v in s.__dict__.items() if k not in ("populations", "_built_inputs", "dataset")}
    rest = {k: v for k, v in rest.items() if v > 3}
    if size + snapsize > 3 or rest:
        print("ROW sim", s.branch_name, "people", s.populations["person"].count, "arrays", round(size), "snapshot", round(snapsize), rest, "parent", getattr(getattr(s, "parent_branch", None), "branch_name", None), flush=True)
every = sum(o.nbytes for o in gc.get_objects() if isinstance(o, np.ndarray)) / 1e6
print("ROW tracked arrays", round(every), flush=True)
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
    lines = [x for x in done.stdout.splitlines() if x.startswith(("ROW", "TOP"))]
    pytest.fail("\n".join([mode, *lines, done.stderr[-600:]]))
