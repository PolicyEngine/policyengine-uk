"""Throwaway: prints figures and fails on purpose."""
import json
from policyengine_uk import Simulation, parameters
from policyengine_uk.data import UKMultiYearDataset
from policyengine_uk.data.economic_assumptions import apply_uprating
from policyengine_uk.system import system
from policyengine_uk.tests.test_year_specific_inputs_uprating import (
    JSA_FACTS, JSA_WEEKS, _observation, _with_person_facts)

SW, R = "jsa_contrib_use_assessed_award", "jsa_contrib_reported"
INDEX = "gov.economic_assumptions.yoy_growth.obr.consumer_price_index"


def data(kind):
    f = {k: v for k, v in JSA_FACTS.items() if k != SW}
    rows = {
        "TF": [{**f, SW: True, JSA_WEEKS: 0, R: 600.0}, {SW: False, R: 60.0}, {}],
        "TF_": [{**f, SW: True, JSA_WEEKS: 0, R: 600.0}, {SW: False}, {}],
        "FTF": [{**f, SW: False, R: 600.0}, {SW: True, JSA_WEEKS: 0}, {SW: False}],
        "F": [{**f, SW: False, R: 600.0}, {}, {}],
    }[kind]
    return UKMultiYearDataset(datasets=[
        _with_person_facts(_observation(2025 + i, JSA_WEEKS), r) for i, r in enumerate(rows)])


def fast():
    p = system.parameters.clone()
    p.get_child(INDEX).update(period="year:2026:5", value=0.5)
    return p


def show(d):
    s = Simulation(dataset=d.copy())
    return [round(float(s.calculate("jsa_contrib", y)[0]), 2) for y in (2025, 2026, 2027)]


def test_probe():
    out = {}
    for kind in ("TF", "TF_", "FTF", "F"):
        def up(d, p=parameters):
            return apply_uprating(d, p)

        def reset(d):
            d.reset_uprating()
            return d

        def edited(d, year, value):
            d[year].person[R] = value
            return d

        def dropped(d, year):
            if R in d[year].person:
                del d[year].person[R]
            return d

        cases = {
            "1": lambda: up(reset(data(kind))),
            "2": lambda: up(reset(up(reset(data(kind))))),
            "3": lambda: up(reset(up(reset(up(reset(data(kind))))))),
            "rr": lambda: up(reset(reset(data(kind)))),
            "1fast": lambda: up(reset(data(kind)), fast()),
            "2fast": lambda: up(reset(up(reset(data(kind)))), fast()),
            "2fast dropped": lambda: up(reset(dropped(up(reset(data(kind))), 2027)), fast()),
            "edit25": lambda: up(reset(edited(up(reset(data(kind))), 2025, 700.0))),
            "edit26": lambda: up(reset(edited(up(reset(data(kind))), 2026, 80.0))),
            "edit26 dropped": lambda: up(reset(dropped(edited(up(reset(data(kind))), 2026, 80.0), 2027))),
            "edit27=0": lambda: up(reset(edited(up(reset(data(kind))), 2027, 0.0))),
            "edit27=60": lambda: up(reset(edited(up(reset(data(kind))), 2027, 60.0))),
            "edit27 no uprate": lambda: up(reset(edited(reset(data(kind)), 2027, 0.0))),
        }
        for name, run in cases.items():
            try:
                out[f"{kind} {name}"] = show(run())
            except Exception as e:
                out[f"{kind} {name}"] = f"{type(e).__name__}: {str(e)[:80]}"
    lines = [f"Error: ZZ {k}: {v}" for k, v in out.items()]
    raise AssertionError("\n" + "\n".join(lines))
