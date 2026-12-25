"""Throwaway: prints figures and fails on purpose."""

import base64
import json
import traceback
import zlib

import h5py
import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation, Simulation, parameters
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



def test_more(tmp_path):
    out = {}
    f = {C: True, T: True}

    def record(key, g):
        try:
            out[key] = g()
        except Exception:
            out[key] = traceback.format_exc()[-300:]

    def one(y, **c):
        return single(y, [45], c)

    def jsa(d):
        s = d if isinstance(d, Simulation) else Simulation(dataset=d)
        return [round(float(s.calculate("jsa_contrib", y)[0]), 2) for y in Y]

    def grow(v):
        p = system.parameters.clone()
        p.get_child(CPI).update(period="year:2026:5", value=v)
        return p

    def edit(d, y, v, name=R):
        d[y].person[name] = v
        return d

    def years(kind, r=600.0):
        first = kind == "on-off"
        return multi(
            {
                2025: one(2025, **{SW: first, **f, W: 0, R: r}),
                2026: one(2026, **{SW: not first, W: 0}),
                2027: one(2027, **{SW: False}),
            }
        )

    def projected(kind, stored=True):
        first = kind == "on-off"
        c = {SW: first} if stored else {}
        d = extend_single_year_dataset(
            one(2025, **{**c, **f, W: 0, R: 600.0}), parameters, end_year=2027
        )
        for y, on in ((2025, first), (2026, not first), (2027, False)):
            d[y].person[SW] = on
        d[2026].person[W] = 0
        return d

    for kind in ("on-off", "off-on-off"):
        starts = {
            "reset": lambda: up(reset(years(kind))),
            "projected": lambda: projected(kind),
            "projected, switch added later": lambda: projected(kind, False),
        }
        for name, start in starts.items():
            k = f"{kind} | {name} | "
            record(k + "as it is", lambda: jsa(start()))
            record(k + "reset", lambda: jsa(up(reset(start()))))
            record(k + "2025 to 0", lambda: jsa(up(reset(edit(start(), 2025, 0.0)))))
            record(k + "2025 to 700", lambda: jsa(up(reset(edit(start(), 2025, 700.0)))))
            record(k + "50%", lambda: jsa(up(reset(start()), grow(0.5))))
            record(k + "-50%", lambda: jsa(up(reset(start()), grow(-0.5))))
            record(k + "no uprating", lambda: jsa(up(reset(reset(start())))))
            record(k + "2027 to 0", lambda: jsa(up(reset(edit(start(), 2027, 0.0)))))
            record(
                k + "2027 to 955.5", lambda: jsa(up(reset(edit(start(), 2027, 955.5))))
            )
            record(
                k + "2026 to 800", lambda: jsa(up(reset(edit(start(), 2026, 800.0))))
            )
            record(
                k + "2027 to 0, saved, twice",
                lambda: jsa(
                    up(reset(reload(up(reset(edit(start(), 2027, 0.0))), tmp_path / "a.h5")))
                ),
            )

    # The usual way to a reset: a simulation's own dataset, with other growth.
    def usual(kind, v, r=None):
        first = kind == "on-off"
        s = Microsimulation(dataset=one(2025, **{SW: first, **f, W: 0, R: 600.0}))
        d = s.dataset
        for y in (2026, 2027):
            d[y].person[SW] = y == 2026 and not first
        if r is not None:
            edit(d, 2025, r)
        d.reset_uprating()
        up(d, grow(v)) if v is not None else up(d)
        return [
            round(float(Microsimulation(dataset=d).calculate("jsa_contrib", y).values[0]), 2)
            for y in Y
        ]

    for kind in ("on-off", "off-on-off"):
        record(f"usual {kind} 50%", lambda: usual(kind, 0.5))
        record(f"usual {kind} 0", lambda: usual(kind, None, 0.0))

    # A core file's dataset, reset afterwards.
    for kind in ("on-off", "off-on-off"):
        for r in (600.0, 0.0, 700.0):

            def run():
                ds = years(kind)
                s = Simulation(
                    dataset=core_file(tmp_path / "c.h5", {y: ds[y] for y in Y})
                )
                return [jsa(s), jsa(up(reset(edit(s.dataset, 2025, r))))]

            record(f"core {kind} {r}", run)

    # Somebody who never uses an assessed award, beside someone who does.
    def beside():
        d = multi(
            {
                2025: single(2025, [45, 45], {SW: [True, False], C: True, T: True, W: 0, R: [600.0, 300.0]}),
                2026: single(2026, [45, 45], {SW: [False, False], R: [50.0, 20.0]}),
                2027: single(2027, [45, 45], {}),
            }
        )
        a = up(reset(d))
        first = get(Simulation(dataset=a), "jsa_contrib")
        a[2025].person[R] = [0.0, 400.0]
        a = up(reset(a))
        return [first, get(Simulation(dataset=a), "jsa_contrib")]

    record("beside", beside)
    raw = base64.b85encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    for i in range(0, len(raw), 390):
        print("ZZ<" + raw[i : i + 390] + ">")
    assert False
