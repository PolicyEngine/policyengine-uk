"""Throwaway look at drawn households."""

import base64
import json
import random
import zlib
from unittest.mock import Mock

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.system import system

SW, MET, CLAIM = (
    "jsa_contrib_use_assessed_award",
    "jsa_contrib_assessed_conditions_met",
    "would_claim_jsa_contrib",
)
EARN, PEN = (
    "jsa_contrib_assessed_weekly_net_earnings",
    "jsa_contrib_assessed_weekly_pension",
)
WEEKS, AGE, REP = (
    "jsa_contrib_assessed_payable_weeks",
    "jsa_contrib_assessed_age",
    "jsa_contrib_reported",
)
HAS_AGE = AGE in system.variables
RATES = {
    **{y: (5790, 7310) for y in range(2015, 2020)},
    2020: (5890, 7435),
    2021: (5920, 7470),
    2022: (6105, 7700),
    2023: (6720, 8480),
    2024: (7170, 9050),
    2025: (7290, 9205),
    2026: (7565, 9555),
    2027: (7830, 9890),
}


def law(year, age, met, claim, earn, pen, weeks):
    if not (met and claim):
        return 0
    rate = RATES[year][age >= 25]
    left = rate - max(round(earn * 100) - 500, 0) - max(round(pen * 100) - 5000, 0)
    return left * min(max(weeks, 0), 26) if left >= 10 else 0


def pack(obj):
    text = base64.b85encode(zlib.compress(json.dumps(obj).encode(), 9)).decode()
    return [f"{i:03d}|{text[j : j + 360]}" for i, j in enumerate(range(0, len(text), 360))]


def tables(year, ids, homes, cols):
    ids = np.array(ids)
    homes = np.array(homes)
    uh = np.unique(homes)
    return UKSingleYearDataset(
        person=pd.DataFrame({"person_id": ids, "person_benunit_id": homes, "person_household_id": homes, **cols}),
        benunit=pd.DataFrame({"benunit_id": uh}),
        household=pd.DataFrame(
            {
                "household_id": uh,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


def core(singles):
    data = {}
    for single in singles:
        for name, values in single.load().items():
            values = np.asarray(values)
            if values.dtype.kind in "OU":
                values = system.variables[name].possible_values.encode(values)
            data.setdefault(name, {})[str(single.time_period)] = values
    return Simulation(dataset=Mock(spec=Dataset, file_path=None, load_dataset=lambda: data))



CPI = {2025: 1, 2026: 618.66 / 600, 2027: 639.82 / 600}
YEARS = (2025, 2026, 2027)
CHOICES = {
    SW: [True, True, False],
    MET: [True] * 9 + [False],
    CLAIM: [True] * 9 + [False],
    EARN: [0.0, 5.0, 20.0, 87.05, 87.06, 90.55],
    PEN: [0.0, 50.0, 50.01, 70.0],
    WEEKS: [0, 1, 10, 13, 26, 27],
    REP: [0.0, 600.0, 955.5],
}


def draw(rng):
    n = rng.choice([1, 2, 3, 4])
    ids = list(range(1, n + 1))
    size = rng.choice([1, 2])
    homes = [1 + i // size for i in range(n)]
    a0 = [rng.choice([22, 23, 24, 25, 40, 61]) for _ in ids]
    cols = {}
    for k, y in enumerate(YEARS):
        c = {"age": [float(a + k) for a in a0]}
        for name, options in CHOICES.items():
            if k == 0 and name in (SW, MET, CLAIM) or rng.random() < 0.55:
                c[name] = [rng.choice(options) for _ in ids]
        if rng.random() < 0.3:
            c[AGE] = [rng.choice([0.0, float(a + k)]) for a in a0]
        cols[y] = c
    order = {y: rng.sample(range(n), n) if rng.random() < 0.5 else list(range(n)) for y in YEARS}
    gone = {y: rng.randrange(n) if rng.random() < 0.4 else None for y in YEARS[1:]}
    return ids, homes, a0, cols, order, gone


def build(ids, homes, cols, order, y, out=None):
    use = {k: v for k, v in cols[y].items() if k != AGE or HAS_AGE}
    ids = [900 + y if i == out else v for i, v in enumerate(ids)]
    rows = sorted(order[y], key=lambda i: homes[i]) if out is None else order[y]
    pick = lambda v: [v[i] for i in rows]
    return tables(y, pick(ids), pick(homes), {k: pick(v) for k, v in use.items()})


def truth(cols, y, i, a0, gone):
    def last(name, default):
        found = [
            (z, cols[z][name][i])
            for z in YEARS
            if z <= y and name in cols[z] and gone.get(z) != i
        ]
        return found[-1] if found else (None, default)

    if last(SW, False)[1]:
        w = cols[y][WEEKS][i] if WEEKS in cols[y] and gone.get(y) != i else 0
        return "A", law(y, a0 + y - 2025, last(MET, False)[1], last(CLAIM, True)[1],
                        last(EARN, 0)[1], last(PEN, 0)[1], w)
    z, v = last(REP, 0)
    return "R", (v * 100 * CPI[y] / CPI[z] if z else 0)


@pytest.mark.parametrize("part", range(8))
def test_datasets(part, tmp_path):
    rng = random.Random(1900 + part)
    rows, total, errors = [], {}, []
    for case in range(5):
        ids, homes, a0, cols, order, gone = draw(rng)
        for route in ("direct", "reset", "core", "coregap", "saved", "input"):
            away = gone if route == "coregap" else {}
            straight = {y: list(range(len(ids))) for y in YEARS}
            singles = [
                build(ids, homes, cols, straight if route in ("direct", "saved") else order, y, away.get(y))
                for y in YEARS
            ]
            try:
                if route in ("direct", "saved"):
                    sim = Simulation(dataset=UKMultiYearDataset(datasets=singles))
                elif route in ("core", "coregap", "input"):
                    sim = core(singles)
                else:
                    d = UKMultiYearDataset(datasets=singles)
                    d.reset_uprating()
                    sim = Simulation(dataset=apply_uprating(d, parameters))
                if route in ("saved", "input"):
                    path = str(tmp_path / f"{case}{route}.h5")
                    sim.dataset.save(path)
                    sim = Simulation(dataset=UKMultiYearDataset(path))
                who = list(sim.calculate("person_id", 2025).astype(int))
                for y in YEARS:
                    got = np.asarray(sim.calculate("jsa_contrib", y)) * 100
                    exported = got
                    if y == YEARS[case % 3]:
                        e = Simulation(dataset=UKSingleYearDataset.from_simulation(sim, y))
                        exported = np.asarray(e.calculate("jsa_contrib", y)) * 100
                    for g, x, pid in zip(got, exported, who):
                        i = ids.index(pid)
                        kind, t = truth(cols, y, i, a0[i], away)
                        turns = a0[i] < 25 <= a0[i] + y - 2025
                        total[route] = total.get(route, 0) + 1
                        if abs(x - g) > 1:
                            rows.append([part, case, route, y, i, "EXPORT", kind, turns, round(float(g)), round(float(x))])
                        if abs(g - t) > 4:
                            rows.append([part, case, route, y, i, "OFF", kind, turns, round(t), round(float(g))])
            except Exception as err:
                errors.append([case, route, type(err).__name__, str(err)[:90]])
    pytest.fail("\n".join([f"DS {part} {total} {len(rows)} {errors[:3]}", *pack(rows)]), pytrace=False)


def test_plain_datasets_same_figures():
    """No switch column: every figure should be the same on both sides."""
    import hashlib

    rng = random.Random(5)
    seen = hashlib.sha256()
    for case in range(12):
        ids, homes, a0, cols, order, gone = draw(rng)
        for y in YEARS:
            for name in (SW, MET, EARN, PEN, WEEKS, AGE):
                cols[y].pop(name, None)
            cols[y]["employment_income"] = [rng.choice([0.0, 9000.0, 30000.0]) for _ in ids]
        for route in ("direct", "core", "reset"):
            singles = [build(ids, homes, cols, {z: list(range(len(ids))) for z in YEARS}, y) for y in YEARS]
            if route == "core":
                sim = core(singles)
            else:
                d = UKMultiYearDataset(datasets=singles)
                if route == "reset":
                    d.reset_uprating()
                    d = apply_uprating(d, parameters)
                sim = Simulation(dataset=d)
            for y in YEARS:
                for name in ("jsa_contrib", "household_net_income", "gov_balance"):
                    seen.update(np.asarray(sim.calculate(name, y), dtype=np.float64).tobytes())
    pytest.fail("HASH " + seen.hexdigest(), pytrace=False)
