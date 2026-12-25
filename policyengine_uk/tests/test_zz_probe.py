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
    return [f"{i:03d}|{text[j : j + 330]}" for i, j in enumerate(range(0, len(text), 330))]


def exact_earn(rng, year, old):
    rate = RATES[year][old]
    return rng.choice(
        [0, 5, 5.01, 4.99, 20, -10, (rate + 490) / 100, (rate + 491) / 100, (rate + 500) / 100, 200]
    )


REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"]


@pytest.mark.parametrize("part", range(4))
def test_situations(part):
    rng = random.Random(100 + part)
    bad, n, net = [], 0, []
    for s in range(12):
        y0 = 2015 + (s + 12 * part) % 11
        years = [y0, y0 + 1, y0 + 2]
        given = [y for y in years if rng.random() < 0.6] or [y0]
        facts_years = [y0] + [y for y in years[1:] if rng.random() < 0.4]
        people, benunits, homes, truth = {}, {}, {}, {}
        for h in range(8):
            members = [f"p{h}_{i}" for i in range(rng.choice([1, 2]))]
            for name in members:
                a0 = rng.choice([22, 23, 24, 25, 40, 60])
                rec = {"age": {y: a0 + y - y0 for y in years}}
                sw = {y: rng.random() < 0.8 for y in facts_years}
                met = {y: rng.random() < 0.9 for y in facts_years}
                claim = {y: rng.random() < 0.9 for y in facts_years}
                earn = {y: exact_earn(rng, y, a0 >= 25) for y in facts_years}
                pen = {y: rng.choice([0, 50, 50.01, 70, 200, -5]) for y in facts_years}
                weeks = {y: rng.choice([-3, 0, 1, 10, 13, 25, 26, 27, 30]) for y in given}
                rep = {y0: rng.choice([0, 600.0, 955.5])}
                rec.update({SW: sw, MET: met, CLAIM: claim, EARN: earn, PEN: pen, WEEKS: weeks, REP: rep})
                rec["employment_income"] = {y: rng.choice([0, 9000, 14000]) for y in [y0]}
                people[name] = rec
                truth[name] = (a0, sw, met, claim, earn, pen, weeks)
            benunits[f"b{h}"] = {
                "members": members,
                "would_claim_uc": {y: True for y in years},
            }
            homes[f"h{h}"] = {
                "members": members,
                "region": {y: rng.choice(REGIONS) for y in years[:1]},
                "rent": {y: rng.choice([0, 6000]) for y in years[:1]},
            }
        sim = Simulation(situation={"people": people, "benunits": benunits, "households": homes})
        for y in years:
            got = sim.calculate("jsa_contrib", y)
            for name, value in zip(people, got):
                a0, sw, met, claim, earn, pen, weeks = truth[name]
                last = max(f for f in facts_years if f <= y)
                if not sw[last]:
                    continue
                want = law(y, a0 + y - y0, met[last], claim[last], earn[last], pen[last], weeks.get(y, 0))
                n += 1
                if abs(want - value * 100) > 0.6:
                    bad.append((y, want, round(float(value) * 100), y in given))
            if y in given:
                net.append([y, [round(float(v) * 100) for v in sim.calculate("household_net_income", y)]])
    raise AssertionError(
        "\n".join([f"SIT {part}: {n} awards, {len(bad)} off the law, own-year {sum(b[3] for b in bad)}: {bad[:4]}", *pack(net)])
    )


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


def draw(rng):
    n = rng.choice([1, 2, 3, 4])
    ids = list(range(1, n + 1))
    homes = [1 + i // rng.choice([1, 2]) for i in range(n)]
    homes = sorted(homes)
    a0 = [rng.choice([23, 24, 25, 40]) for _ in ids]
    years = [2025, 2026, 2027]
    cols = {}
    for k, y in enumerate(years):
        c = {"age": [float(a + k) for a in a0]}
        for name, draw_one in (
            (SW, lambda: rng.random() < 0.6),
            (MET, lambda: rng.random() < 0.9),
            (CLAIM, lambda: rng.random() < 0.9),
            (EARN, lambda: rng.choice([0.0, 5.0, 20.0])),
            (PEN, lambda: rng.choice([0.0, 50.0, 70.0])),
            (WEEKS, lambda: rng.choice([0, 10, 13, 26])),
            (REP, lambda: rng.choice([0.0, 600.0, 955.5])),
        ):
            if k == 0 and name in (SW, MET, CLAIM) or rng.random() < 0.55:
                c[name] = [draw_one() for _ in ids]
        if HAS_AGE_DRAW and rng.random() < 0.3:
            c[AGE] = [rng.choice([0.0, a + k]) for a in a0]
        cols[y] = c
    return ids, homes, a0, years, cols


HAS_AGE_DRAW = True


@pytest.mark.parametrize("part", range(4))
def test_datasets(part, tmp_path):
    rng = random.Random(900 + part)
    rows, lines = [], []
    for case in range(12):
        ids, homes, a0, years, cols = draw(rng)
        if not HAS_AGE:
            use = {y: {k: v for k, v in c.items() if k != AGE} for y, c in cols.items()}
        else:
            use = cols

        def singles():
            return [tables(y, ids, homes, use[y]) for y in years]

        for route in ("direct", "reset", "core", "reset-saved"):
            try:
                if route == "direct":
                    sim = Simulation(dataset=UKMultiYearDataset(datasets=singles()))
                elif route == "core":
                    sim = core(singles())
                else:
                    d = UKMultiYearDataset(datasets=singles())
                    d.reset_uprating()
                    d = apply_uprating(d, parameters)
                    if route == "reset-saved":
                        p = str(tmp_path / f"{case}.h5")
                        d.save(p)
                        d = UKMultiYearDataset(p)
                        d.reset_uprating()
                        d = apply_uprating(d, parameters)
                    sim = Simulation(dataset=d)
                for y in years:
                    got = sim.calculate("jsa_contrib", y)
                    ex = Simulation(dataset=UKSingleYearDataset.from_simulation(sim, y)).calculate("jsa_contrib", y) if route != "reset-saved" else got
                    rows.append([part, case, route, y, [round(float(v) * 100, 1) for v in got], [round(float(v) * 100, 1) for v in ex]])
            except Exception as e:
                rows.append([part, case, route, type(e).__name__, str(e)[:80], []])
    raise AssertionError("\n".join([f"DS {part}", *pack(rows)]))


def test_special(tmp_path):
    out = []

    def say(label, fn):
        try:
            v = fn()
        except Exception as e:
            v = f"{type(e).__name__}: {str(e)[:150]}"
        out.append(f"{label}: {v}")

    r = lambda a: [round(float(v), 2) for v in a]
    base = lambda **k: tables(2025, [1, 2], [1, 2], {"age": 45.0, SW: False, MET: True, CLAIM: True, REP: [600.0, 955.5], **k})

    # policyengine.py: create_datasets, then _uk_runtime_dataset.
    def pe():
        sim = Simulation(dataset=base())
        t = {y: sim.dataset[y] for y in (2025, 2027)}
        cut = lambda y: UKSingleYearDataset(
            person=t[y].person.copy(), benunit=t[y].benunit.copy(), household=t[y].household.copy(),
            fiscal_year=y, isa_income_contract=dict(t[y].isa_income_contract),
        )
        projected = extend_single_year_dataset(cut(2025), system.parameters)
        joined = UKMultiYearDataset(datasets=[cut(2027) if y == 2027 else projected[y] for y in sorted(projected.years)])
        alone = Simulation(dataset=cut(2027))
        s = Simulation(dataset=joined)
        return r(sim.calculate(REP, 2027)), "pe.py run", r(s.calculate("jsa_contrib", 2027)), "slice alone", r(alone.calculate("jsa_contrib", 2027))

    say("policyengine.py", pe)

    def missing():
        a = base()
        b = tables(2026, [3, 2], [1, 2], {"age": 45.0, SW: [True, False], REP: [50.0, 123.0], WEEKS: [5, 0]})
        s = core([a, b])
        return [r(s.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)]

    say("core, person 1 missing in 2026", missing)

    def missing2():
        a = base()
        b = tables(2026, [3, 2], [1, 2], {"age": 45.0})
        s = core([a, b])
        return [r(s.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)]

    say("core, person 1 missing, no report in 2026", missing2)

    def missing3():
        d = UKMultiYearDataset(datasets=[base(), tables(2026, [3, 2], [1, 2], {"age": 45.0, SW: [True, False], REP: [50.0, 123.0]})])
        d.reset_uprating()
        s = Simulation(dataset=apply_uprating(d, parameters))
        return [r(s.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)]

    say("reset, person 1 missing in 2026", missing3)

    def later():
        s = Simulation(dataset=base(**{SW: True}))
        s.set_input(WEEKS, 2026, np.array([10, 26]))
        res = [r(s.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)]
        ex = []
        for y in (2025, 2026, 2027):
            e = Simulation(dataset=UKSingleYearDataset.from_simulation(s, y))
            ex.append(r(e.calculate("jsa_contrib", y)))
        return res, "exports", ex, "clone", r(s.clone().calculate("jsa_contrib", 2027)), "branch", r(s.get_branch("x").calculate("jsa_contrib", 2027))

    say("weeks set later", later)

    def sub():
        s = Simulation(dataset=base(**{SW: [True, False], WEEKS: [10, 0]}))
        s.subsample(n=2, seed=1)
        return [r(s.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)]

    say("subsample", sub)

    def frame():
        s = Simulation(dataset=base(**{SW: [True, False], WEEKS: [26, 0]}))
        df = s.to_input_dataframe()
        t = Simulation(dataset=df)
        return [r(t.calculate("jsa_contrib", y)) for y in (2025, 2026, 2027)], [c for c in df.columns if "jsa" in c][:12]

    say("input table", frame)

    def many(y0):
        reps = [round(100.37 * i, 2) for i in range(1, 51)]
        ids = list(range(1, 51))
        s = Simulation(dataset=tables(y0, ids, ids, {"age": 45.0, SW: False, REP: reps}))
        t = Simulation(dataset=tables(y0, ids, ids, {"age": 45.0, REP: reps}))
        return [round(float(np.abs(s.calculate("jsa_contrib", y) - t.calculate("jsa_contrib", y)).max()), 4) for y in range(y0, 2033)]

    say("switch column against none 2025", lambda: many(2025))
    say("switch column against none 2023", lambda: many(2023))
    say("switch column against none 2019", lambda: many(2019))

    def reform():
        from policyengine_uk.utils.scenario import Scenario

        sc = Scenario(parameter_changes={"gov.economic_assumptions.yoy_growth.obr.consumer_price_index": {"2027": 0.5}})
        s = Simulation(dataset=base(), scenario=sc)
        t = Simulation(dataset=tables(2025, [1, 2], [1, 2], {"age": 45.0, REP: [600.0, 955.5]}), scenario=sc)
        return r(s.calculate("jsa_contrib", 2027)), r(t.calculate("jsa_contrib", 2027))

    say("inflation reform, with and without the column", reform)
    raise AssertionError("\n".join(out))
