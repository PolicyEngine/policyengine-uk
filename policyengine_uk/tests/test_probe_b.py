import json
import traceback

import numpy as np
import pandas as pd

from policyengine_uk import Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.system import system
from policyengine_uk.tests.test_year_specific_inputs_uprating import (
    JSA_FACTS,
    JSA_WEEKS,
    _core_file,
    _observation,
    _with_person_facts,
)

EARN = "jsa_contrib_assessed_weekly_net_earnings"


def two(year, ids=(1, 2), **facts):
    ids = list(ids)
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 45,
                **facts,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=year,
    )


def jsa(s, years=(2025, 2026, 2027)):
    return [s.calculate("jsa_contrib", y).tolist() for y in years]


def missing_person(tmp):
    # person 1 isn't in the 2026 records but is in 2027's
    base = two(2025, **JSA_FACTS, **{JSA_WEEKS: [16, 0]})
    later = {
        ("person_id", 2026): [3, 2],
        ("jsa_contrib_use_assessed_award", 2026): [True, True],
        (JSA_WEEKS, 2026): [5, 10],
        ("person_id", 2027): [1, 2],
        (JSA_WEEKS, 2027): [10, 0],
    }
    s = Simulation(dataset=_core_file(tmp / "m.h5", base, later))
    return jsa(s), [
        s.calculate("jsa_contrib_use_assessed_award", y).tolist()
        for y in (2025, 2026, 2027)
    ]


def more_weeks(tmp):
    base = _with_person_facts(_observation(2025, JSA_WEEKS, 10), JSA_FACTS)
    return jsa(Simulation(dataset=_core_file(tmp / "g.h5", base, {(JSA_WEEKS, 2026): [26]})))


def bsp_export(tmp):
    base = two(
        2025,
        bsp_add_calculated_award=True,
        bsp_higher_instalments=0,
        bsp_standard_instalments=[3, 0],
        bsp_instalments_received_before_year=0,
    )
    s = Simulation(dataset=base)
    a = [s.calculate("bsp_calculated", y).tolist() for y in (2025, 2026)]
    e = UKSingleYearDataset.from_simulation(s, 2026)
    return a, Simulation(dataset=e).calculate("bsp_calculated", 2026).tolist()


def string_rate(tmp):
    base = two(
        2025,
        bsp_add_calculated_award=True,
        bsp_initial_payment_year=[2025, 0],
        bsp_higher_instalments=0,
        bsp_standard_instalments=0,
        bsp_instalments_received_before_year=0,
    )
    later = {
        ("bsp_initial_payment_rate", 2025): np.array([b"HIGHER", b"UNKNOWN"]),
        ("bsp_initial_payment_rate", 2026): np.array([b"UNKNOWN", b"STANDARD"]),
        ("bsp_initial_payment_year", 2026): [0, 2026],
        ("bsp_higher_instalments", 2026): [0, 0],
        ("bsp_standard_instalments", 2026): [0, 0],
        ("bsp_instalments_received_before_year", 2026): [-1, 0],
    }
    s = Simulation(dataset=_core_file(tmp / "s.h5", base, later))
    return [
        (s.calculate("bsp_calculated", y).tolist(),
         [str(v) for v in s.calculate("bsp_initial_payment_rate", y).tolist()])
        for y in (2025, 2026, 2027)
    ]


def core_no_assumptions(tmp):
    base = two(2025, **JSA_FACTS, **{JSA_WEEKS: [16, 0]})
    later = {(JSA_WEEKS, 2026): [10, 10], (EARN, 2026): [0.0, 20.0]}
    p = _core_file(tmp / "n.h5", base, later)
    s = Simulation(dataset=p)
    c = s.clone()
    df = Simulation(dataset=s.to_input_dataframe())
    return jsa(s), jsa(c), jsa(df)


def switch_off(tmp):
    base = two(2025, **JSA_FACTS, jsa_contrib_reported=600.0, **{JSA_WEEKS: [16, 0]})
    later = {("jsa_contrib_use_assessed_award", 2026): [False, True]}
    return jsa(Simulation(dataset=_core_file(tmp / "o.h5", base, later)))


def reset_mixed(tmp):
    d = UKMultiYearDataset(
        datasets=[
            two(2025, **JSA_FACTS, **{JSA_WEEKS: [16, 0]}),
            two(2026, ids=(2, 1), **{JSA_WEEKS: [0, 0], EARN: [90.0, 20.0]}),
            two(2027, ids=(2, 1), **{JSA_WEEKS: [3, 10]}),
        ]
    )
    before = jsa(Simulation(dataset=d.copy()))
    d.reset_uprating()
    return before, jsa(Simulation(dataset=d))


def test_probe(tmp_path):
    out = {}
    for f in (missing_person, more_weeks, bsp_export, string_rate, core_no_assumptions, switch_off, reset_mixed):
        try:
            out[f.__name__] = f(tmp_path)
        except Exception as e:
            out[f.__name__] = repr(e)[:300]
    for k, v in out.items():
        print("E  ", k, json.dumps(v))
    raise AssertionError("\n".join(f"{k} {json.dumps(v)}" for k, v in out.items()))
