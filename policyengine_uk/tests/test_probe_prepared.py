import types, datetime, enum, time, pickle
from collections import Counter
import numpy as np, pandas as pd
from policyengine_core.entities.role import Role
from policyengine_core.tracers import FullTracer
from policyengine_uk import Simulation, Microsimulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_prepared_baseline import local_data, VAT, values

ATOMS = (type(None), bool, int, float, complex, str, bytes, type, types.FunctionType,
         types.BuiltinFunctionType, types.ModuleType, np.dtype, np.generic,
         datetime.date, enum.Enum, Role, types.GetSetDescriptorType)

def graph(root):
    seen, stack = {}, [(root, "")]
    while stack:
        obj, path = stack.pop()
        if isinstance(obj, ATOMS) or id(obj) in seen:
            continue
        seen[id(obj)] = (obj, path)
        if isinstance(obj, pd.DataFrame):
            for c in obj.columns:
                a = obj[c].to_numpy()
                stack.append((a, f"{path}[{c}]"))
            stack.append((obj.attrs, path + ".attrs"))
            continue
        if isinstance(obj, (pd.Series, pd.Index)):
            continue
        if isinstance(obj, np.ndarray):
            if obj.size:
                seen[("buffer", obj.__array_interface__["data"][0])] = (obj, path + ".data")
            continue
        if isinstance(obj, types.MethodType):
            stack.append((obj.__self__, path + ".__self__")); continue
        if isinstance(obj, dict):
            for k, v in list(obj.items()):
                stack.append((v, f"{path}[{str(k)[:60]}]")); stack.append((k, path + ".key"))
        elif isinstance(obj, (list, tuple, set, frozenset)):
            for i, v in enumerate(list(obj)):
                stack.append((v, f"{path}[{i}]"))
        for k, v in list(getattr(obj, "__dict__", {}).items()):
            stack.append((v, f"{path}.{k}"))
        for cls in type(obj).__mro__:
            slots = cls.__dict__.get("__slots__", ())
            for s in (slots,) if isinstance(slots, str) else slots:
                if s not in ("__dict__", "__weakref__") and hasattr(obj, s):
                    stack.append((getattr(obj, s), f"{path}.{s}"))
    return seen

import re
def kinds(g, keys):
    c = Counter(); eg = {}
    for k in keys:
        o, p = g[k]
        if isinstance(o, (tuple, frozenset)): continue
        q = re.sub(r"\[[^\]]*\]", "[]", p)
        q = re.sub(r"\.(gov|household|baseline)\..*(\.[a-z_]+\[?)", r".\1...\2", q)
        key = (type(o).__name__, q[-70:])
        c[key] += 1; eg.setdefault(key, p[-150:])
    return "\n".join(f"{n} {k} e.g. {eg[k]}" for k, n in c.most_common(60))


def test_times(tmp_path):
    import policyengine_uk.utils.prepared_baseline as h
    path = local_data(tmp_path / "a.h5", gains=True)
    s = Scenario(parameter_changes={VAT: 0.22})
    def clock(f):
        t = time.perf_counter(); r = f(); return time.perf_counter() - t, r
    Simulation(dataset=path)
    tb, _ = clock(lambda: Simulation(dataset=path))
    tp, prepared = clock(lambda: Simulation.prepare_baseline(dataset=path))
    tf, _ = clock(lambda: Simulation(dataset=path, scenario=s))
    tr, _ = clock(lambda: Simulation(dataset=path, scenario=s, prepared_baseline=prepared))
    tr2, _ = clock(lambda: Simulation(dataset=path, scenario=s, prepared_baseline=prepared))
    tc, _ = clock(lambda: prepared._simulation.clone())
    ti = clock(lambda: h._independent_copy(prepared._simulation))[0] if hasattr(h, "_independent_copy") else None
    tk = clock(lambda: h._package_fingerprint("policyengine_uk"))[0] if hasattr(h, "_package_fingerprint") else clock(h._core_fingerprint)[0]
    raise AssertionError(f"TIMES current law {tb:.2f} prepare {tp:.2f} fresh {tf:.2f} reused {tr:.2f} {tr2:.2f} one clone {tc:.2f} copy {ti} fingerprint {tk:.2f}")

def test_attributes(tmp_path):
    path = local_data(tmp_path / "a.h5", gains=True)
    s = Scenario(parameter_changes={VAT: 0.22})
    prepared = Microsimulation.prepare_baseline(dataset=path, trace=True)
    fresh = Microsimulation(dataset=path, scenario=s, trace=True)
    reused = Microsimulation(dataset=path, scenario=s, trace=True, prepared_baseline=prepared)
    out = []
    for level in ("outer", "inner"):
        x, y = fresh.baseline, reused.baseline
        if level == "inner": x, y = x.baseline, y.baseline
        for where, p, q in (("sim", vars(x), vars(y)), ("system", vars(x.tax_benefit_system), vars(y.tax_benefit_system))):
            for k in sorted(p.keys() | q.keys()):
                u, v = p.get(k, "ABSENT"), q.get(k, "ABSENT")
                same = type(u) is type(v)
                if same and isinstance(u, (type(None), bool, int, str, list, dict, set, tuple)):
                    try: same = bool(u == v)
                    except Exception: same = "?"
                if same is not True:
                    out.append(f"{level} {where}.{k}: {type(u).__name__} {str(u)[:80]!r} | {type(v).__name__} {str(v)[:80]!r}")
        out.append(f"{level} trees {len(getattr(x.tracer, "trees", []))} {len(getattr(y.tracer, "trees", []))} tracer {type(x.tracer).__name__} {type(y.tracer).__name__}")
        out.append(f"{level} branches {list(x.branches)} {list(y.branches)}")
        hx = {n: h for pop in x.populations.values() for n, h in pop._holders.items()}
        hy = {n: h for pop in y.populations.values() for n, h in pop._holders.items()}
        out.append(f"{level} holders only fresh {sorted(hx.keys()-hy.keys())[:9]} only reused {sorted(hy.keys()-hx.keys())[:9]}")
        out.append(f"{level} holder attrs {sorted(vars(next(iter(hx.values()))))}")
    try:
        out.append("pickle " + str(len(pickle.dumps(prepared))))
    except Exception as e:
        out.append(f"pickle {type(e).__name__} {e}"[:300])
    raise AssertionError("\nE  ".join(out))

def test_core_file(tmp_path):
    import h5py
    out = []
    for name in ("core.h5", "core.H5"):
        path = tmp_path / name
        with h5py.File(path, "w") as f:
            for k, v in {"person_id": [1, 2], "benunit_id": [1, 2], "household_id": [1, 2], "person_benunit_id": [1, 2], "person_household_id": [1, 2], "age": [40, 50], "employment_income": [30000.0, 18000.0], "household_weight": [1.0, 2.0], "region": np.array(["LONDON", "WALES"], dtype="S6"), "council_tax": [0.0, 0.0], "rent": [0.0, 0.0], "is_household_head": [True, True], "state_pension": [0.0, 0.0], "tenure_type": np.array(["OWNED_OUTRIGHT"] * 2, dtype="S14")}.items():
                f.create_dataset(f"{k}/2025", data=np.array(v))
        for how in ("fresh", "prepared"):
            try:
                s = Scenario(parameter_changes={VAT: 0.22})
                kw = {} if how == "fresh" else {"prepared_baseline": Simulation.prepare_baseline(dataset=path)}
                sim = Simulation(dataset=path, scenario=s, **kw)
                out.append(f"{name} {how} {values(sim.baseline, 'employment_income', 2025)} {type(sim.baseline.dataset).__name__}")
            except Exception as e:
                out.append(f"{name} {how} {type(e).__name__} {str(e)[:200]} " + str([(x.filename[-30:], x.lineno) for x in __import__('traceback').extract_tb(e.__traceback__)][-3:]))
    raise AssertionError("\nE  ".join(out))
