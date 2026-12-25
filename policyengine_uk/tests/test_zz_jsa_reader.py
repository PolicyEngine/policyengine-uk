"""Throwaway: prints figures and fails on purpose."""

import base64
import json
import traceback
import zlib

import h5py
import numpy as np
import pandas as pd

from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import (
    apply_uprating,
    extend_single_year_dataset,
)
from policyengine_uk.system import system
from policyengine_uk.utils.scenario import Scenario

SW = "jsa_contrib_use_assessed_award"
W = "jsa_contrib_assessed_payable_weeks"
R = "jsa_contrib_reported"
C = "jsa_contrib_assessed_conditions_met"
T = "would_claim_jsa_contrib"
E = "jsa_contrib_assessed_weekly_net_earnings"
P = "jsa_contrib_assessed_weekly_pension"
CPI = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"
Y = (2025, 2026, 2027)
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"]
N = 14


def single(y, ages, columns, order=None, homes=None):
    n = len(ages)
    ids = np.arange(1, n + 1)
    h = (ids + 1) // 2 if homes is None else np.asarray(homes)
    person = pd.DataFrame(
        {
            "person_id": ids,
            "person_benunit_id": h,
            "person_household_id": h,
            "age": np.asarray(ages, dtype=float),
            **columns,
        }
    )
    if order is not None:
        person = person.iloc[order].reset_index(drop=True)
    hh = np.unique(h)
    return UKSingleYearDataset(
        person=person,
        benunit=pd.DataFrame({"benunit_id": hh}),
        household=pd.DataFrame(
            {
                "household_id": hh,
                "household_weight": 1.0,
                "region": [REGIONS[i % 5] for i in range(len(hh))],
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=y,
    )


def core_file(path, years):
    ys = sorted(years)
    with h5py.File(path, "w") as f:
        for name, v in years[ys[0]].load().items():
            if v.dtype.kind in "OU":
                v = system.variables[name].possible_values.encode(np.asarray(v))
            f.create_dataset(f"{name}/{ys[0]}", data=v)
        for y in ys[1:]:
            for name, v in years[y].person.items():
                if name not in ("person_benunit_id", "person_household_id", "age"):
                    f.create_dataset(f"{name}/{y}", data=v.to_numpy())
    return str(path)


def multi(years):
    return UKMultiYearDataset(datasets=[years[y] for y in sorted(years)])


def up(d, p=parameters):
    return apply_uprating(d, p)


def reset(d):
    d.reset_uprating()
    return d


def reload(d, path):
    d.save(str(path))
    return UKMultiYearDataset(str(path))


def get(s, v, ys=Y):
    return [
        np.round(np.asarray(s.calculate(v, y)).astype(float), 3).tolist() for y in ys
    ]


def draw(seed):
    r = np.random.default_rng(77000 + seed)
    ages = r.integers(18, 64, N)
    pick = {
        SW: lambda: r.random(N) < 0.45,
        W: lambda: r.choice([-1, 0, 0, 2, 10, 16, 25, 26, 27, 52], N),
        R: lambda: r.choice([-20.0, 0.0, 0.0, 0.01, 333.33, 600.0, 955.5], N),
        C: lambda: r.random(N) < 0.9,
        T: lambda: r.random(N) < 0.9,
        E: lambda: r.choice([-1.0, 0.0, 5.0, 5.01, 20.0, 100.45, 100.46, 300.0], N),
        P: lambda: r.choice([0.0, 50.0, 50.01, 70.0, 145.45, 145.46], N),
        "bsp_add_calculated_award": lambda: r.random(N) < 0.7,
        "bsp_reported": lambda: r.choice([0.0, 100.0], N),
    }
    chance = {W: 0.6, SW: 0.55, R: 0.55, C: 0.3, T: 0.3, E: 0.35, P: 0.35}
    out = {}
    for y in Y:
        c = {}
        for name, f in pick.items():
            v = f()
            if r.random() < chance.get(name, 0.4) + (0.4 if y == 2025 else 0):
                c[name] = v
        counts = {
            "bsp_higher_instalments": r.choice([0, 0, 2, 4], N),
            "bsp_standard_instalments": r.choice([0, 0, 1, 3], N),
            "bsp_instalments_received_before_year": r.choice([0, 0, 2], N),
        }
        if r.random() < 0.6:
            c.update(counts)
        order = None if y == 2025 or r.random() < 0.4 else r.permutation(N)
        out[y] = (c, order)
    return ages, out


def test_probe(tmp_path):
    out = {}
    for y in Y:
        p = parameters(f"{y}-04-30").gov.dwp.JSA.contrib
        out[f"rate {y}"] = [
            float(p.amount_18_24) if hasattr(p, "amount_18_24") else None,
            float(p.amount_over_25),
        ]
        cpi = parameters.gov.economic_assumptions.indices.obr.consumer_price_index
        out[f"cpi {y}"] = float(cpi(f"{y}-01-01"))

    def record(key, f):
        try:
            out[key] = f()
        except Exception:
            out[key] = traceback.format_exc()[-300:]

    def sims(d):
        s = d if isinstance(d, Simulation) else Simulation(dataset=d)
        return {v: get(s, v) for v in ("jsa_contrib", "bsp_calculated", R)}

    for seed in range(16):
        ages, d = draw(seed)

        def fresh():
            return {y: single(y, ages, *d[y]) for y in Y}

        f = tmp_path / f"{seed}.h5"
        routes = {
            "direct": lambda: multi(fresh()),
            "r1": lambda: up(reset(multi(fresh()))),
            "r2": lambda: up(reset(up(reset(multi(fresh()))))),
            "r3s": lambda: reload(
                up(reset(reload(up(reset(up(reset(multi(fresh()))))), f))),
                tmp_path / f"{seed}b.h5",
            ),
            "core": lambda: Simulation(
                dataset=core_file(tmp_path / f"{seed}c.h5", fresh())
            ),
        }
        for name, build in routes.items():
            record(f"draw {seed} {name}", lambda: sims(build()))

    # Situations: three people in one to three homes, with sparse entries.
    for seed in range(40):
        r = np.random.default_rng(5000 + seed)
        homes = int(r.integers(1, 4))
        people = {}
        entered = []
        for i, n in enumerate("abc"):
            q = {"age": {y: int(r.choice([24, 40])) for y in (2025, 2026)}}
            for name, v in {
                SW: lambda: bool(r.random() < 0.8),
                C: lambda: bool(r.random() < 0.9),
                T: lambda: bool(r.random() < 0.9),
                W: lambda: int(r.choice([0, 10, 16, 26])),
                E: lambda: float(r.choice([0, 20, 200])),
                R: lambda: float(r.choice([0, 600])),
            }.items():
                q[name] = {
                    y: v() for y in (2025, 2026) if r.random() < (0.9, 0.3)[y - 2025]
                }
                if name == W:
                    entered += [y for y in q[name]]
            people[n] = q
        groups = {
            f"g{j}": {"members": [n for i, n in enumerate("abc") if i % homes == j]}
            for j in range(homes)
        }

        def run():
            s = Simulation(
                situation={"people": people, "benunits": groups, "households": groups}
            )
            return {
                "entered": sorted(set(entered)),
                **{
                    v: get(s, v, (2025, 2026, 2027))
                    for v in ("jsa_contrib", SW, C, T, W, E, R, "age")
                },
            }

        record(f"situation {seed}", run)

    f = {C: True, T: True}
    keep = tmp_path / "x.h5"

    def one(y, hid=1, **c):
        return single(y, [c.pop("age", 45)], c, homes=[hid])

    def jsa(d, ys=Y):
        s = d if isinstance(d, Simulation) else Simulation(dataset=d)
        return [round(float(s.calculate("jsa_contrib", y)[0]), 2) for y in ys]

    # The reviewer's households.
    for name, first, second in (
        ("P1 zero", {W: 0, R: 600.0}, {R: 0.0}),
        ("P1 reverse", {W: 10, R: 0.0}, {R: 955.5}),
    ):

        def years():
            return {
                2025: one(2025, **{SW: True, **f, **first}),
                2026: one(2026, **{SW: False, **second}),
                2027: one(2027),
            }

        record(f"{name} direct", lambda: jsa(multi(years())))
        record(f"{name} reset", lambda: jsa(up(reset(multi(years())))))
        record(
            f"{name} core", lambda: jsa(Simulation(dataset=core_file(keep, years())))
        )

    def ages():
        return {
            2025: one(2025, age=24, **{SW: True, **f, W: 10, E: 0.0, P: 0.0}),
            2026: one(2026, age=25, **{SW: True, **f, W: 10}),
        }

    def age_core():
        years = ages()
        path = core_file(keep, years)
        with h5py.File(path, "a") as file:
            file.create_dataset("age/2026", data=[25.0])
        return jsa(Simulation(dataset=path), (2025, 2026))

    record("P2 age core", age_core)
    record("P2 age direct", lambda: jsa(multi(ages()), (2025, 2026)))

    def pair(a, b, homes):
        g = (
            {"x": {"members": ["a"]}, "y": {"members": ["b"]}}
            if homes == 2
            else {"x": {"members": ["a", "b"]}}
        )
        s = Simulation(
            situation={"people": {"a": a, "b": b}, "benunits": g, "households": g}
        )
        return {v: get(s, v, (2025, 2026)) for v in ("jsa_contrib", SW, E)}

    def who(weeks, **more):
        return {
            "age": {2025: 40, 2026: 40},
            SW: {2025: True},
            C: {2025: True},
            T: {2025: True},
            W: weeks,
            **more,
        }

    for homes in (1, 2):
        record(
            f"P2 switch {homes}",
            lambda: pair(
                who({2025: 16, 2026: 10}),
                who({2025: 26}, **{SW: {2025: True, 2026: False}}),
                homes,
            ),
        )
        record(
            f"P2 earnings {homes}",
            lambda: pair(
                who({2025: 0, 2026: 10}, **{E: {2025: 200}}),
                who({2025: 0, 2026: 10}, **{E: {2025: 0, 2026: 20}}),
                homes,
            ),
        )
    for weeks in (None, 10):
        more = {} if weeks is None else {W: weeks}
        record(
            f"P3 household 7, {weeks}",
            lambda: jsa(
                up(
                    reset(
                        multi(
                            {
                                2025: one(2025, **{SW: True, **f, W: 0, E: 0.0}),
                                2026: one(2026, 7, **{E: 200.0}, **more),
                                2027: one(2027, **{W: 10}),
                            }
                        )
                    )
                )
            ),
        )

    # The closing reader's sequence.
    for entered_ in (0.0, 955.5):

        def closing():
            d = up(
                reset(
                    multi(
                        {
                            2025: one(2025, **{SW: True, **f, W: 0, R: 600.0}),
                            2026: one(2026, **{SW: False, R: 60.0}),
                            2027: one(2027),
                        }
                    )
                )
            )
            before = jsa(d)
            d[2027].person[R] = entered_
            return [before, jsa(d), jsa(up(reset(d)))]

        record(f"closing {entered_}", closing)

    # Off in the first year, on, off again, without a later report.
    p50 = system.parameters.clone()
    p50.get_child(CPI).update(period="year:2026:5", value=0.5)

    def back():
        return multi(
            {
                2025: one(2025, **{SW: False, **f, R: 600.0}),
                2026: one(2026, **{SW: True, W: 0}),
                2027: one(2027, **{SW: False}),
            }
        )

    def edit(d, y, name, v):
        d[y].person[name] = v
        return d

    record("back once", lambda: jsa(up(reset(back()))))
    record("back twice", lambda: jsa(up(reset(up(reset(back()))))))
    record("back twice, no uprating", lambda: jsa(up(reset(reset(back())))))
    record(
        "back 2025 to 700",
        lambda: jsa(up(reset(edit(up(reset(back())), 2025, R, 700.0)))),
    )
    record("back 50%", lambda: jsa(up(reset(up(reset(back()))), p50)))
    record("back own 0 in 2027", lambda: jsa(up(reset(edit(back(), 2027, R, 0.0)))))

    # The same person, but the later years come from a projection. One reset.
    def projected(source=None):
        d = extend_single_year_dataset(
            one(2025, **{SW: False, **f, R: 600.0}), parameters, end_year=2027
        )
        d[2026].person[SW] = True
        d[2026].person[W] = 0
        d[2027].person[SW] = False
        return d

    record("projected, no reset", lambda: jsa(projected()))
    record("projected, one reset", lambda: jsa(up(reset(projected()))))
    record(
        "projected, 2025 to 700, one reset",
        lambda: jsa(up(reset(edit(projected(), 2025, R, 700.0)))),
    )
    record("projected, 50%, one reset", lambda: jsa(up(reset(projected()), p50)))

    def dropped():
        d = edit(projected(), 2025, R, 700.0)
        for y in (2026, 2027):
            del d[y].person[R]
        return jsa(up(reset(d)))

    record("projected, 2025 to 700, column dropped, one reset", dropped)

    # A reform of the rate, and an exported year.
    def rate():
        s = Simulation(
            dataset=multi(
                {
                    2025: one(2025, **{SW: True, **f, W: 26, R: 5.0}),
                    2026: one(2026, **{W: 10}),
                    2027: one(2027),
                }
            ),
            scenario=Scenario(
                parameter_changes={
                    "gov.dwp.JSA.contrib.amount_over_25": {"2026": 100}
                }
            ),
        )
        return jsa(s)

    record("rate £100", rate)
    raw = base64.b85encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    size = 390
    print(f"LEN {len(raw)}")
    print()
    for i in range(0, len(raw), size):
        print("ZZ<" + raw[i : i + size] + ">")
    assert False
