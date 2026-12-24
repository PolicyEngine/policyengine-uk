import copy
import time
from datetime import date

import numpy as np
import pandas as pd
import pytest

from policyengine_core.reforms import Reform
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import *
from policyengine_uk.tests.test_school_travel_saved_inputs import (
    FACTS,
    PREFIX,
    STATUS,
    _children,
    _dataset,
    _status,
    _text,
)

T = {k: _text(v) for k, v in FACTS.items()}
REV = T | {"verified_date_of_birth": "2015-06-15"}


def run(cases):
    out = []
    for name, f in cases:
        try:
            r = f()
        except Exception as e:
            r = f"{type(e).__name__}: {str(e)[:150]}"
        out.append(f"{name} => {r}")
    pytest.fail("\n".join(o.replace("\n", " ") for o in out), pytrace=False)


def dic(**k):
    return lambda: _status(_children(REV | k), 2026)


def setin(**k):
    def f():
        s = _children(REV)
        for a, v in k.items():
            s.set_input(PREFIX + a, 2026, v)
        return _status(s, 2026)

    return f


def data(**k):
    return lambda: _status(Microsimulation(dataset=_dataset(2026, **REV | k)), 2026)


def h5(tmp_path, **k):
    def f():
        p = tmp_path / f"{time.time_ns()}.h5"
        _dataset(2026, **REV | k).save(p)
        return _status(Microsimulation(dataset=UKSingleYearDataset(p)), 2026)

    return f


def test_a(tmp_path):
    cases = [("base", dic())]
    for v in (0.5, 1.9, 2.9, False):
        cases.append((f"dict basis {v}", dic(financial_basis=v)))
        cases.append((f"set basis {v}", setin(financial_basis=[v])))
    cases.append(("dict csa -0.5", dic(compulsory_school_age=-0.5)))
    for a, b in (("2026-06", "2015-06-15"), ("2026-06-14", "2015-06-15"), ("2026-06-15", "2015-06-15"), ("2026-06-15", "2015-06"), ("2026-06-15", "2015-06-16")):
        k = dict(assessment_date=a, verified_date_of_birth=b)
        cases += [(f"dict {a} {b}", dic(**k)), (f"set {a} {b}", setin(**k)), (f"h5 {a} {b}", h5(tmp_path, **k))]
    run(cases)


def axis(*axes, **k):
    def f():
        people = {"c": {PREFIX + n: {2026: v} for n, v in (REV | k).items()}, "p": {"age": {2026: 40}}}
        s = Simulation(situation={"people": people, "benunits": {"b": {"members": ["c", "p"]}}, "households": {"h": {"members": ["c", "p"]}}, "axes": [[{"period": 2026} | a for a in axes]]})
        return list(np.asarray(s.calculate(STATUS, 2026)))[::2], type(s.get_holder(PREFIX + "financial_basis").get_array("2026")).__name__

    return f


def frame(values, field, dtype=None):
    def f():
        d = _dataset(2026, **REV)
        d.person = pd.concat([d.person] * 2, ignore_index=True)
        d.person["person_id"] = [1, 2]
        d.person[PREFIX + field] = pd.Series(values, dtype=dtype)
        return _status(Microsimulation(dataset=d), 2026)

    return f


def test_b():
    D = PREFIX + "assessment_date"
    run([
        ("axis date nums", axis({"name": D, "min": 20600, "max": 20619, "count": 2})),
        ("axis birth nums", axis({"name": PREFIX + "verified_date_of_birth", "min": 16000, "max": 17000, "count": 2})),
        ("axis basis", axis({"name": PREFIX + "financial_basis", "min": 0, "max": 3, "count": 4})),
        ("axis basis off", axis({"name": PREFIX + "financial_basis", "min": -1, "max": 5, "count": 7})),
        ("axis basis 2nd person", axis({"name": PREFIX + "financial_basis", "min": 0, "max": 1, "count": 2, "index": 1})),
        ("axis income", axis({"name": "employment_income", "min": 0, "max": 1, "count": 2, "index": 1})),
        ("axis bool", axis({"name": PREFIX + "financial_basis", "min": True, "max": True, "count": 1})),
        ("choice none", frame(["YES", None], "qualifying_school")),
        ("choice string NA", frame(["YES", None], "qualifying_school", "string")),
        ("choice cat", frame(["YES", "NO"], "qualifying_school", "category")),
        ("choice Int64", frame([0, 1], "qualifying_school", "Int64")),
        ("choice Int64 NA", frame([0, None], "qualifying_school", "Int64")),
        ("choice obj ints", frame([0, 1], "qualifying_school", object)),
        ("choice obj mixed", frame([0, "YES"], "qualifying_school", object)),
        ("date none", frame(["2026-06-15", None], "assessment_date")),
        ("date string NA", frame(["2026-06-15", None], "assessment_date", "string")),
        ("date obj NA", frame(["2026-06-15", pd.NA], "assessment_date", object)),
        ("date float32 nan", frame([np.nan, np.nan], "assessment_date", "float32")),
        ("date float nan", frame([np.nan, np.nan], "assessment_date")),
        ("date cat", frame(["2026-06-15", "2026-06-15"], "assessment_date", "category")),
        ("date objects", frame([date(2026, 6, 15), None], "assessment_date")),
        ("dt", frame(pd.to_datetime(["2026-06-15", None]), "assessment_date")),
        ("dt tz", frame(pd.to_datetime(["2026-06-15", None]).tz_localize("UTC"), "assessment_date")),
        ("dt 10h", frame(pd.to_datetime(["2026-06-15 10:00", None]), "assessment_date")),
        ("dist nan", frame([2.5, None], "walking_distance")),
        ("dist Float64 NA", frame([2.5, None], "walking_distance", "Float64")),
        ("dist int", frame([3, 4], "walking_distance")),
        ("dist str", frame(["2.5", "3"], "walking_distance")),
        ("dist bool", frame([True, False], "walking_distance")),
        ("dist float32", frame([2.1, 2.0], "walking_distance", "float32")),
    ])


def test_c():
    from policyengine_uk.utils.school_travel import SchoolTravelFact as F, SchoolTravelFinancialBasis as B

    nan = float("nan")
    run([
        ("dict nan dist", dic(walking_distance=nan)),
        ("dict text nan dist", dic(walking_distance="nan")),
        ("dict None dist", dic(walking_distance=None)),
        ("set nan dist", setin(walking_distance=[nan])),
        ("set None dist", setin(walking_distance=[None])),
        ("set None scalar dist", setin(walking_distance=None)),
        ("set text dist", setin(walking_distance="2.5")),
        ("set sum dist", setin(walking_distance="1+1.5")),
        ("dict complex", dic(walking_distance=2 + 1j)),
        ("dict huge", dic(walking_distance=10**400)),
        ("dict 1_0", dic(road_distance="1_0")),
        ("dict count 3", dic(nearer_suitable_school_count=3)),
        ("dict count '2'", dic(nearer_suitable_school_count="2")),
        ("dict member", dic(qualifying_school=F.YES)),
        ("dict other member", dic(qualifying_school=B.TARGETED_FSM_512ZB4)),
        ("set member", setin(qualifying_school=[F.YES])),
        ("set name scalar", setin(qualifying_school="NO")),
        ("set True scalar", setin(qualifying_school=True)),
        ("set 0 scalar", setin(qualifying_school=0)),
        ("set 1.0 scalar", setin(qualifying_school=1.0)),
        ("dict 1.0", dic(qualifying_school=1.0)),
        ("dict '1'", dic(qualifying_school="1")),
        ("dict list", dic(qualifying_school=["YES"])),
        ("dict date list", dic(assessment_date=["2026-06-15"])),
        ("dict date bytes", dic(assessment_date=b"2026-06-15")),
        ("dict date nan", dic(assessment_date=nan)),
        ("dict date ''", dic(assessment_date="")),
        ("set date None", setin(assessment_date=[None])),
        ("set date nan arr", setin(assessment_date=np.array([nan]))),
        ("set date inf", setin(assessment_date=[float("inf")])),
        ("set date far", setin(assessment_date=np.array(["10000-01-01"], "datetime64[D]"))),
        ("set date neg", setin(verified_date_of_birth=np.array(["-0001-01-01"], "datetime64[D]"))),
        ("dict date week", dic(assessment_date=np.datetime64("2026-06-15", "W"))),
        ("dict date Z", dic(assessment_date="2026-06-15T00:00:00Z")),
        ("dict compact", dic(assessment_date="20260615")),
        ("dict iso week", dic(assessment_date="2026-W25-1")),
        ("dict newline", dic(assessment_date="2026-06-15\n")),
        ("dict arabic", dic(assessment_date="٢٠٢٦-06-15")),
        ("dict month period", lambda: _status(Simulation(situation={"people": {"c": {PREFIX + k: {"2026-06": v} for k, v in REV.items()}}}), 2026)),
        ("two people scalar", lambda: _children(REV, REV).set_input(PREFIX + "assessment_date", 2026, "2026-06-15")),
        ("flat month", lambda: _status(Simulation(situation={PREFIX + k: {2026: v} for k, v in (REV | {"assessment_date": "2026-06"}).items()}), 2026)),
        ("flat ok", lambda: _status(Simulation(situation={PREFIX + k: {2026: v} for k, v in REV.items()}), 2026)),
        ("flat bool", lambda: _status(Simulation(situation={PREFIX + k: {2026: v} for k, v in (REV | {"walking_distance": True}).items()}), 2026)),
    ])


def test_d():
    W = PREFIX + "walking_distance"
    people = {"c": {PREFIX + k: {2026: v} for k, v in REV.items()}, "p": {"age": {2026: 40}}}
    situation = {"people": people, "households": {"h": {"members": ["c", "p"], "region": {2026: "SCOTLAND"}}}}

    def sim(reform=None):
        return Simulation(situation=copy.deepcopy(situation), reform=reform)

    class neutral(Reform):
        def apply(self):
            self.neutralize_variable(W)

    plain = type(W, (Variable,), dict(value_type=float, entity=Person, label="x", definition_period=YEAR, default_value=9))

    class replaced(Reform):
        def apply(self):
            self.replace_variable(plain)

    upd = type(W, (Variable,), dict(label="y"))

    class updated(Reform):
        def apply(self):
            self.update_variable(upd)

    dplain = type(PREFIX + "assessment_date", (Variable,), dict(value_type=date, entity=Person, label="x", definition_period=YEAR))

    class dreplaced(Reform):
        def apply(self):
            self.replace_variable(dplain)

    def later(r):
        def f():
            s = sim()
            a = _status(s, 2026)
            s.apply_reform(r)
            b = _status(s, 2026)
            s.set_input(W, 2026, np.array([1.5, -1]))
            return a, b, _status(s, 2026)

        return f

    def ds(r):
        return lambda: _status(Microsimulation(dataset=_dataset(2026, **REV), reform=r), 2026)

    def branch():
        s = sim()
        b = s.get_branch("x")
        b.set_input(PREFIX + "assessment_date", 2026, ["2026-06-14", None])
        return _status(b, 2026), _status(s, 2026)

    def big():
        n = 200_000
        s = sim()
        from policyengine_uk.utils.school_travel import check_school_travel_input as chk

        v = s.tax_benefit_system.variables
        t = time.time()
        chk(v[PREFIX + "assessment_date"], np.full(n, np.datetime64("2026-06-15", "ns")))
        t1 = time.time()
        chk(v[PREFIX + "assessment_date"], np.full(n, "2026-06-15"))
        return round(t1 - t, 2), round(time.time() - t1, 2)

    par = Reform.from_dict({"gov.dfe.school_travel.secondary_maximum_road_distance": {"2026-01-01.2026-12-31": 4}}, country_id="uk")
    run([
        ("base", lambda: _status(sim(), 2026)),
        ("clone", lambda: _status(sim().clone(), 2026)),
        ("param", lambda: _status(sim(par), 2026)),
        ("neutral", lambda: _status(sim(neutral), 2026)),
        ("replaced", lambda: _status(sim(replaced), 2026)),
        ("updated", lambda: _status(sim(updated), 2026)),
        ("dreplaced", lambda: _status(sim(dreplaced), 2026)),
        ("later param", later(par)),
        ("later neutral", later(neutral)),
        ("later replaced", later(replaced)),
        ("later updated", later(updated)),
        ("ds param", ds(par)), ("ds neutral", ds(neutral)), ("ds replaced", ds(replaced)), ("ds dreplaced", ds(dreplaced)), ("ds updated", ds(updated)),
        ("branch", branch), ("big", big),
        ("2025", lambda: _status(sim(), 2025)), ("2027", lambda: _status(sim(), 2027)),
        ("month", lambda: list(np.asarray(sim().calculate(STATUS, "2026-06")))),
    ])
