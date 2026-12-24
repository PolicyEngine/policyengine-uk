import numpy as np
Y = (2024, 2025, 2026, 2027)
SW, W, R = "jsa_contrib_use_assessed_award", "jsa_contrib_assessed_payable_weeks", "jsa_contrib_reported"
C, T, E, P = "jsa_contrib_assessed_conditions_met", "would_claim_jsa_contrib", "jsa_contrib_assessed_weekly_net_earnings", "jsa_contrib_assessed_weekly_pension"
N = 12
VALUES = {
    W: [-3, 0, 0, 1, 10, 16, 26, 27, 40],
    R: [-50.0, 0.0, 0.0, 600.0, 955.5, 1234.56],
    E: [-5.0, 0.0, 5.0, 20.0, 97.45, 100.45, 100.46, 101.0],
    P: [-10.0, 0.0, 50.0, 70.0, 145.45, 145.46],
}
CHANCE = {SW: (0.8, 0.6, 0.5, 0.4), W: (0.8, 0.6, 0.6, 0.5), R: (0.8, 0.6, 0.6, 0.6), C: (0.9, 0.3, 0.3, 0.3), T: (0.9, 0.3, 0.3, 0.3), E: (0.5, 0.3, 0.3, 0.3), P: (0.5, 0.3, 0.3, 0.3)}


def draw(seed):
    r = np.random.default_rng(1000 + seed)
    ages = r.integers(19, 62, N)
    out = {}
    for i, y in enumerate(Y):
        c = {}
        for name, chance in CHANCE.items():
            if name == SW:
                v = r.random(N) < (0.5, 0.5, 0.4, 0.3)[i]
            elif name in (C, T):
                v = r.random(N) < 0.9
            else:
                v = r.choice(VALUES[name], N)
            if r.random() < chance[i]:
                c[name] = v
        order = np.arange(N) if i == 0 or r.random() < 0.4 else r.permutation(N)
        out[y] = (c, order)
    return ages, out
import base64
import json
import traceback
import zlib

import h5py
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.system import system

REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST", "SOUTH_WEST"]


def single(y, ages, columns, order=None):
    n = len(ages)
    ids = np.arange(1, n + 1)
    h = (ids - 1) // 2 + 1
    person = pd.DataFrame({"person_id": ids, "person_benunit_id": h, "person_household_id": h, "age": np.asarray(ages, dtype=float), **columns})
    if order is not None:
        person = person.iloc[order].reset_index(drop=True)
    hh = np.unique(h)
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": hh}),
        household=pd.DataFrame({"household_id": hh, "household_weight": 1.0, "region": [REGIONS[i % 6] for i in range(len(hh))], "tenure_type": "OWNED_OUTRIGHT", "rent": 0.0, "council_tax": 0.0}),
        fiscal_year=y,
    )


def build(route, years, path, **kw):
    ys = sorted(years)
    if route == "core":
        with h5py.File(path, "w") as f:
            for name, v in years[ys[0]].load().items():
                if v.dtype.kind in "OU":
                    v = system.variables[name].possible_values.encode(np.asarray(v))
                f.create_dataset(f"{name}/{ys[0]}", data=v)
            for y in ys[1:]:
                for name, v in years[y].person.items():
                    if name in ("person_benunit_id", "person_household_id", "age"):
                        continue
                    f.create_dataset(f"{name}/{y}", data=v.to_numpy())
        return Simulation(dataset=str(path), **kw)
    m = UKMultiYearDataset(datasets=[years[y] for y in ys])
    if route != "direct":
        m.reset_uprating()
        m = apply_uprating(m, parameters)
    if route == "resetfile":
        m.save(str(path))
        m = UKMultiYearDataset(str(path))
    return Simulation(dataset=m, **kw)


def get(s, v, y):
    return np.round(np.asarray(s.calculate(v, y)).astype(float), 3).tolist()


def test_probe(tmp_path):
    out = {}
    for y in Y:
        p = parameters(f"{y}-04-30").gov.dwp.JSA.contrib
        out[f"rate {y}"] = [float(p.amount_18_24), float(p.amount_over_25)] if hasattr(p, "amount_18_24") else repr(p)[:600]
        cpi = parameters.gov.economic_assumptions.indices.obr.consumer_price_index
        out[f"cpi {y}"] = float(cpi(f"{y}-01-01"))
    for seed in range(30):
        ages, d = draw(seed)
        for route in ("direct", "reset", "resetfile", "core"):
            if route == "resetfile" and seed % 3:
                continue
            try:
                s = build(route, {y: single(y, ages, *d[y]) for y in Y}, tmp_path / f"{seed}{route}.h5")
                out[f"{seed} {route}"] = [get(s, "jsa_contrib", y) for y in Y]
            except Exception as e:
                out[f"{seed} {route}"] = repr(e)[:200]

    def case(name):
        def wrap(f):
            try:
                out["case " + name] = f()
            except Exception:
                out["case " + name] = traceback.format_exc()[-500:]
        return wrap

    on = {SW: [True, False], C: True, T: True}

    def two(y, **c):
        return single(y, [45, 45], c)

    for route in ("direct", "reset", "core"):
        for name, weeks, first, second in (("zero report", 0, 600.0, 0.0), ("positive report", 10, 0.0, 955.5)):
            @case(f"P1 {name} {route}")
            def _():
                s = build(route, {2025: two(2025, **on, **{W: weeks, R: first}), 2026: two(2026, **{SW: False, R: second})}, tmp_path / f"p{route}{weeks}.h5")
                return {v: [get(s, v, y) for y in (2025, 2026, 2027)] for v in ("jsa_contrib", "social_security_income")}

        @case(f"cpi reform and flat {route}")
        def _():
            from policyengine_uk.scenarios import no_economic_assumptions
            from policyengine_uk.utils.scenario import Scenario
            res = {}
            for label, sc in (("cpi", Scenario(parameter_changes={"gov.economic_assumptions.yoy_growth.obr.consumer_price_index": {"2026": 0.5, "2027": 0.5}})), ("flat", no_economic_assumptions), ("rate", Scenario(parameter_changes={"gov.dwp.JSA.contrib.amount_over_25": {"2026": 100}}))):
                s = build(route, {2025: two(2025, **on, **{W: 10, R: 600.0}), 2026: two(2026, **{SW: [False, True], W: 10, R: 100.0}), 2027: two(2027)}, tmp_path / f"c{route}{label}.h5", scenario=sc)
                res[label] = [get(s, "jsa_contrib", y) for y in (2025, 2026, 2027)]
            return res

        @case(f"micro and reload {route}")
        def _():
            s = build(route, {2025: two(2025, **on, **{W: 10, R: 600.0}), 2026: two(2026, **{SW: False, R: [100.0, 7.0]}), 2027: two(2027)}, tmp_path / f"m{route}.h5")
            f = str(tmp_path / f"m2{route}.h5")
            s.dataset.save(f)
            m = Microsimulation(dataset=f)
            fr = Simulation(dataset=s.to_input_dataframe())
            c = s.clone()
            sy = Simulation(dataset=UKSingleYearDataset.from_simulation(s, 2026))
            return {k: [get(x, "jsa_contrib", y) for y in ys] for k, x, ys in (("sim", s, (2025, 2026, 2027)), ("micro", m, (2025, 2026, 2027)), ("frame", fr, (2025, 2026, 2027)), ("clone", c, (2025, 2026, 2027)), ("export", sy, (2026, 2027)))}

    def person(weeks, extra):
        return {"age": {2025: 40, 2026: 40}, SW: {2025: True}, C: {2025: True}, T: {2025: True}, W: weeks, **extra}

    def situation(a, b, homes):
        ab = {"people": {"a": a, "b": b}}
        if homes == 1:
            return {**ab, "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}}, "households": {"h": {"members": ["a", "b"]}}}
        return {**ab, "benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}}, "households": {"h": {"members": ["a"]}, "g": {"members": ["b"]}}}

    for homes in (1, 2):
        @case(f"P2 switch homes {homes}")
        def _():
            s = Simulation(situation=situation(person({2025: 16, 2026: 10}, {}), person({2025: 26}, {SW: {2025: True, 2026: False}}), homes))
            return [get(s, "jsa_contrib", y) for y in (2025, 2026)] + [get(s, SW, 2026)]

        @case(f"P2 earnings homes {homes}")
        def _():
            s = Simulation(situation=situation(person({2025: 0, 2026: 10}, {E: {2025: 200}}), person({2025: 0, 2026: 10}, {E: {2025: 0, 2026: 20}}), homes))
            return [get(s, "jsa_contrib", 2026), get(s, E, 2026)]

        @case(f"S1 weeks given for a only homes {homes}")
        def _():
            s = Simulation(situation=situation(person({2025: 16, 2026: 10}, {}), person({2025: 26}, {}), homes))
            return [get(s, "jsa_contrib", y) for y in (2025, 2026, 2027)] + [get(s, W, 2026)]

        @case(f"S1 bsp instalments homes {homes}")
        def _():
            b = lambda when: {"age": {2025: 40, 2026: 40}, "bsp_add_calculated_award": {2025: True}, **{k: {y: v for y in when} for k, v in (("bsp_higher_instalments", 4), ("bsp_standard_instalments", 0), ("bsp_instalments_received_before_year", 0))}}
            s = Simulation(situation=situation(b((2025, 2026)), b((2025,)), homes))
            return [get(s, "bsp_calculated", y) for y in (2025, 2026, 2027)]

    @case("P2 age core")
    def _():
        ys = {y: single(y, [a, 45], {**on, W: 10}) for y, a in ((2025, 24), (2026, 25))}
        f = tmp_path / "age.h5"
        return [get(build(r, ys, f), "jsa_contrib", 2026) for r in ("direct", "core")]

    def alone(y, hid, **c):
        d = single(y, [45], c)
        d.person["person_household_id"] = hid
        d.household["household_id"] = hid
        return d

    solo = {SW: True, C: True, T: True}
    for weeks in (None, 10):
        @case(f"P3 household 7 weeks {weeks}")
        def _():
            c = {E: 200.0} if weeks is None else {E: 200.0, W: weeks}
            s = build("reset", {2025: alone(2025, 1, **solo, **{E: 0.0, W: 0}), 2026: alone(2026, 7, **c), 2027: alone(2027, 1, **{W: 10})}, None)
            return [get(s, "jsa_contrib", y) for y in (2025, 2026, 2027)]

    for a_leaves in (False, True):
        @case(f"S2 edit after a reset, another leaver {a_leaves}")
        def _():
            m = UKMultiYearDataset(datasets=[two(2025, **{SW: [a_leaves, True], C: True, T: True, W: 0, R: 600.0}), two(2026, **({SW: False, R: [50.0, 60.0]} if a_leaves else {SW: False})), two(2027)])
            m.reset_uprating()
            m = apply_uprating(m, parameters)
            m[2027].person[R] = [0.0, 0.0]
            before = get(Simulation(dataset=m.copy()), "jsa_contrib", 2027)
            m.reset_uprating()
            m = apply_uprating(m, parameters)
            return [before] + [get(Simulation(dataset=m), "jsa_contrib", y) for y in (2025, 2026, 2027)]

    raw = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    print()
    for i in range(0, len(raw), 380):
        print("ZZ" + raw[i : i + 380])
    assert False
