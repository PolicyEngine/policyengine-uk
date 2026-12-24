import numpy as np
from policyengine_uk import Simulation

Y = 2026


def family(name, flag=None, weeks=None, household=None):
    parent = {"age": {Y: 30}, "employment_income": {Y: 0}}
    if weeks is not None:
        parent["healthy_start_pregnancy_paid_weeks"] = {Y: weeks}
    unit = {"members": [f"p{name}", f"c{name}"], "universal_credit": {Y: 1000}}
    if flag is not None:
        unit["would_claim_healthy_start"] = {Y: flag}
    return {f"p{name}": parent, f"c{name}": {"age": {Y: 1}}}, unit


FAMILIES = [(None, None), (None, 20), (False, None), (True, None), (True, 20)]
EXPECTED = [241.80, 334.80, 0, 241.80, 334.80]


def situation(families, one_household=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (flag, weeks) in enumerate(families):
        people, unit = family(i, flag, weeks)
        s["people"].update(people)
        s["benunits"][f"b{i}"] = unit
        key = "h" if one_household else f"h{i}"
        h = s["households"].setdefault(key, {"members": [], "region": {Y: "LONDON"}})
        h["members"] += list(people)
    return s


def paid(s):
    return np.asarray(
        Simulation(situation=s).calculate("healthy_start_vouchers", Y, map_to="benunit")
    )


def test_five_families():
    np.testing.assert_allclose(paid(situation(FAMILIES)), EXPECTED, atol=0.01)


def test_one_household():
    got = paid(situation(FAMILIES, one_household=True))
    print("ONE HOUSEHOLD", got)
    np.testing.assert_allclose(got, [0, 0, 0, 241.80, 334.80], atol=0.01)
