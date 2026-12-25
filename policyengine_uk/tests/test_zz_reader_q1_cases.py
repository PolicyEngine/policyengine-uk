"""Throwaway cases for a review. Not for merging."""
from copy import deepcopy
from unittest.mock import patch

import numpy as np
import pytest

from policyengine_uk import Simulation
import importlib

mod = importlib.import_module("policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with")
from policyengine_uk.tests.test_zz_reader_q1 import main_weights

Y = 2026
D = "housing_benefit_non_dep_deductions"


def home(rents, *, age=75, flags=True, residence=None, sam=0, tenure="RENT_FROM_COUNCIL", rent=12000, y=Y, extra=None, shares=None, plain=False):
    val = (lambda v: v) if plain else (lambda v: {str(y): v})
    people, units = {}, {}
    for i, x in enumerate(rents):
        people[f"t{i}"] = {"age": val(age), "is_household_head": val(i == 0)}
        if flags:
            people[f"t{i}"]["is_liable_for_household_rent"] = val(True)
        units[f"t{i}"] = {"members": [f"t{i}"]}
        if not flags and i:
            units[f"t{i}"]["liable_for_share_of_household_rent"] = val(True)
        if shares:
            units[f"t{i}"]["share_of_household_rent"] = val(shares[i])
        if x is not None:
            units[f"t{i}"]["benunit_rent"] = val(x)
    people["sam"] = {"age": val(30), "employment_income": val(sam), "weekly_hours": val(37 if sam else 0), "is_household_head": val(False)}
    units["sam"] = {"members": ["sam"]}
    if residence:
        units["sam"]["non_dependant_normally_resides_with"] = val(residence)
    s = {"people": people, "benunits": units, "households": {"h": {"members": list(people), "rent": val(rent), "tenure_type": val(tenure)}}}
    if extra:
        extra(s)
    return s


def missing_unit(s):
    del s["benunits"]["sam"]


def lodger(s):
    p = s["people"]["sam"]
    p["rent_paid_as_lodger"] = {str(Y): 2000}
    p["householder_rent_agreement_type"] = {str(Y): "COMMERCIAL"}
    p["householder_relationship"] = {str(Y): "NOT_RELATED"}


def young(s):
    s["people"]["kid"] = {"age": {str(Y): 18}, "current_education": {str(Y): "UPPER_SECONDARY"}, "is_liable_for_household_rent": {str(Y): True}}
    s["benunits"]["t1"]["members"].append("kid")
    s["households"]["h"]["members"].append("kid")


def axes(s):
    s["axes"] = [[{"name": "employment_income", "count": 3, "min": 0, "max": 40000, "period": str(Y), "index": 2}]]


def rent_axes(s):
    s["axes"] = [[{"name": "benunit_rent", "count": 3, "min": 0, "max": 9000, "period": str(Y), "index": 0}]]


CASES = {
    "two 3000/9000": lambda: home([3000, 9000]),
    "liable-share flag only": lambda: home([3000, 9000], flags=False),
    "both others pay nil, Sam with others": lambda: home([12000, 0, 0], residence="OTHER_JOINT_OCCUPIERS"),
    "others 1000/3000, Sam with others": lambda: home([8000, 1000, 3000], residence="OTHER_JOINT_OCCUPIERS"),
    "Sam head only": lambda: home([0, 12000], residence="HOUSEHOLD_HEAD_FAMILY"),
    "sam not in benunits, one rent left out": lambda: home([None, 9000], extra=missing_unit),
    "sam not in benunits, all rents": lambda: home([3000, 9000], extra=missing_unit),
    "sam lodger pays head; 3 tenants": lambda: home([2000, 4000, 6000], extra=lodger),
    "18yo joint tenant in t1": lambda: home([3000, 9000], extra=young),
    "axes sam wage": lambda: home([3000, 9000], extra=axes),
    "axes sam wage, rent left out": lambda: home([None, 12000], extra=axes),
    "axes over t0 rent": lambda: home([None, 9000], extra=rent_axes),
    "shares .5/.5 and rents": lambda: home([3000, 9000], shares=[0.5, 0.5]),
    "shares .25/.75 no rents": lambda: home([None, None], shares=[0.25, 0.75]),
    "private rent": lambda: home([3000, 9000], tenure="RENT_PRIVATELY"),
    "rents without dates": lambda: home([3000, 9000], plain=True),
    "None/12000": lambda: home([None, 12000]),
}


def show(sim, years=(Y,)):
    out = []
    for y in years:
        out.append(f"{y}: ded {np.round(sim.calculate(D, y), 2).tolist()} rent {np.round(sim.calculate('housing_benefit_eligible_rent', y), 2).tolist()} hb {np.round(sim.calculate('housing_benefit', y), 2).tolist()}")
    return " | ".join(out)


def attempt(f):
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:150]}"


def test_cases():
    lines = []
    for name, make in CASES.items():
        s = make()
        new = attempt(lambda: show(Simulation(situation=deepcopy(s))))
        with patch.object(mod, "_hb_rent_weights", main_weights):
            old = attempt(lambda: show(Simulation(situation=deepcopy(s))))
        lines += [f"* {name}", f"  new  {new}", f"  main {old}"]
    s = home([3000, 9000])
    lines.append("* years " + attempt(lambda: show(Simulation(situation=s), (2025, 2026, 2027))))
    s = home([None, 12000])
    a = Simulation(situation=s)
    lines.append("* None/12000 rebuilt from its dataset " + attempt(lambda: show(Simulation(dataset=a.dataset))))
    r = Simulation(situation=s, reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2027-12-31": 15000}})
    lines.append("* reform " + show(r) + " baseline " + show(r.baseline))
    s = home([None, 9000])
    a = Simulation(situation=s)
    c = a.clone()
    c.set_input("benunit_rent", Y, [3000, 9000, 0])
    lines.append("* clone set " + show(c) + " parent " + show(a))
    b = Simulation(situation=s)
    show(b)
    b.set_input("benunit_rent", Y, [3000, 9000, 0])
    lines.append("* set after a calculation " + show(b))
    pytest.fail("\n".join(x[:390] for x in lines))
