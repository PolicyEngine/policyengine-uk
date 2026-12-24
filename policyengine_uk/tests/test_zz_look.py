import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_child_maintenance_service_rates import (
    CONFIRMED, PREFIX, YEAR, _income_route, _simulation, _variable)

OUT = ("weekly_rate", "weekly_rate_after_shared_care")
BARE = {"qualifying_children": 2, "shared_care_nights": 104}


def show(sim):
    r = {}
    for o in OUT:
        r[o] = (sim.calculate(f"{PREFIX}{o}", YEAR).tolist(), sim.calculate(f"{PREFIX}{o}_available", YEAR).tolist())
    r["basic"] = sim.calculate(f"{PREFIX}basic_rate_component_available", YEAR).tolist()
    return r


def attempt(f):
    try:
        return show(f())
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:110]}"


def dataset(facts, region="LONDON"):
    return Simulation(dataset=UKSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "person_benunit_id": [1], "person_household_id": [1], "age": [35],
                             **{_variable(k): [v] for k, v in facts.items()}}),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "region": [region],
                                "tenure_type": ["OWNED_OUTRIGHT"], "rent": [0.0], "council_tax": [0.0]}),
        fiscal_year=2026))


def setin(name, value, facts):
    sim = _simulation(facts)
    sim.set_input(_variable(name), YEAR, value)
    return sim


def cached(name, value, facts):
    sim = _simulation(facts)
    sim.get_holder(_variable(name)).put_in_cache(np.array([value]), YEAR)
    return sim


def test_show():
    L = []
    for v in (4.5, -0.5, 1.9, 65540, 65535, "nonsense", "", True, None):
        L.append(("situation route", v, attempt(lambda: _simulation(BARE | {"assessed_route": v}))))
    for v in (np.array([4.5]), np.array([65540]), np.array([65535]), np.array(["nonsense"]), np.array([""]), np.array([None]), np.array([True]), [-1], -1, np.array([-1], dtype=object)):
        L.append(("set_input route", repr(v), attempt(lambda: setin("assessed_route", v, BARE))))
    for v in (-1, 5, 65540, 4.5, "NIL_RATE", "nonsense"):
        L.append(("dataset route", v, attempt(lambda: dataset(BARE | {"assessed_route": v}))))
    for n in ("assessed_gross_weekly_income", "qualifying_children", "relevant_other_children", "shared_care_nights"):
        for facts in (_income_route(156), _income_route(600), CONFIRMED):
            L.append(("cached nan", n, facts["assessed_route"], attempt(lambda: cached(n, np.nan, facts))))
        L.append(("dataset nan", n, attempt(lambda: dataset(_income_route(156) | {n: np.nan}))))
        L.append(("dataset inf", n, attempt(lambda: dataset(_income_route(156) | {n: np.inf}))))
        L.append(("dataset -inf", n, attempt(lambda: dataset(_income_route(156) | {n: -np.inf}))))
    for v in (np.inf, -np.inf, 2, -1, 0.5):
        L.append(("confirmed", v, attempt(lambda: _simulation(CONFIRMED | {"basic_rate_assessment_confirmed": v}))))
    for r in ("NIL_RATE", "FLAT_RATE_BENEFIT"):
        for v in (-np.inf, np.inf, -5):
            L.append((r, "unused income and others", v, attempt(lambda: _simulation(BARE | {"assessed_route": r, "assessed_gross_weekly_income": v, "relevant_other_children": v}))))
    for v in (-1, 99):
        sim = _simulation(_income_route(156))
        sim.get_holder("country").delete_arrays()
        sim.set_input("region", YEAR, np.array([v]))
        L.append(("region", v, attempt(lambda: sim)))
    L.append(("zero income", attempt(lambda: _simulation(_income_route(0)))))
    L.append(("worked", attempt(lambda: _simulation(_income_route(156)))))
    pytest.fail("\n".join(str(x) for x in L))
