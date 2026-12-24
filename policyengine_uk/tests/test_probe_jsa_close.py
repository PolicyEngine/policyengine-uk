"""Throwaway: draw people, years and routes, and print the awards."""
import base64, json, zlib
import numpy as np, pandas as pd, h5py, pytest
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.system import system

Y = (2025, 2026, 2027)
SW, W, R = "jsa_contrib_use_assessed_award", "jsa_contrib_assessed_payable_weeks", "jsa_contrib_reported"
C, T, E, P = "jsa_contrib_assessed_conditions_met", "would_claim_jsa_contrib", "jsa_contrib_assessed_weekly_net_earnings", "jsa_contrib_assessed_weekly_pension"
B, H, S, V = "bsp_add_calculated_award", "bsp_higher_instalments", "bsp_standard_instalments", "bsp_instalments_received_before_year"
N = 30

def draw(seed):
    r = np.random.default_rng(seed)
    out = {}
    for i, y in enumerate(Y):
        c = {}
        def put(name, values, chance):
            if r.random() < chance: c[name] = values
        put(SW, r.random(N) < (0.7, 0.45, 0.4)[i], (0.95, 0.7, 0.4)[i])
        put(W, r.choice([0, 0, 1, 10, 16, 26], N), (0.9, 0.6, 0.5)[i])
        put(R, r.choice([0.0, 0.0, 600.0, 955.5, 1234.56], N), (0.9, 0.7, 0.6)[i])
        put(C, r.random(N) < 0.9, (0.95, 0.3, 0.3)[i])
        put(T, r.random(N) < 0.9, (0.95, 0.3, 0.3)[i])
        put(E, r.choice([0.0, 5.0, 20.0, 101.0], N), (0.6, 0.3, 0.3)[i])
        put(P, r.choice([0.0, 50.0, 70.0], N), (0.6, 0.3, 0.3)[i])
        if r.random() < (0.8, 0.5, 0.4)[i]:
            c[B] = r.random(N) < 0.6
        if r.random() < (0.8, 0.5, 0.4)[i]:
            c[H], c[S], c[V] = r.integers(0, 4, N), np.zeros(N, int), np.zeros(N, int)
        put("bsp_reported", r.choice([0.0, 300.0], N), 0.5)
        out[y] = c
    return out

def single(y, c):
    ids = np.arange(1, N + 1)
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": 45, **c}),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0, "region": "LONDON", "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=y)

def run(route, d, path):
    if route == "core":
        with h5py.File(path, "w") as f:
            for name, v in single(Y[0], d[Y[0]]).load().items():
                if v.dtype.kind in "OU": v = system.variables[name].possible_values.encode(np.asarray(v))
                f.create_dataset(f"{name}/{Y[0]}", data=v)
            for y in Y[1:]:
                for name, v in d[y].items(): f.create_dataset(f"{name}/{y}", data=v)
        return Simulation(dataset=str(path))
    m = UKMultiYearDataset(datasets=[single(y, d[y]) for y in Y])
    if route == "reset":
        m.reset_uprating(); m = apply_uprating(m, parameters)
    return Simulation(dataset=m)

def test_probe(tmp_path):
    out = {}
    for seed in range(24):
        for route in ("direct", "reset", "core"):
            try:
                s = run(route, draw(seed), tmp_path / f"{seed}.h5")
                out[f"{seed} {route}"] = [[np.round(s.calculate(v, y).astype(float), 2).tolist() for y in Y] for v in ("jsa_contrib", "bsp")]
            except Exception as e:
                out[f"{seed} {route}"] = repr(e)[:150]
    raw = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    print()
    for i in range(0, len(raw), 380): print("ZZ" + raw[i:i + 380])
    assert False
