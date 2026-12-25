"""Throwaway: situations with an empty family or home for #3635. Always fails with a table."""
import copy

import numpy as np
import pytest

from policyengine_uk import Simulation

Y = 2025


def p(age=30, **more):
    return {**({"age": {Y: age}} if age is not None else {}), **{k: {Y: v} for k, v in more.items()}}


FAM = {"would_claim_uc": {Y: False}}
CASES = {
    "one adult 30": {"people": {"a": p()}, "benunits": {"f": FAM}},
    "one adult, benunit singular": {"people": {"a": p()}, "benunit": FAM},
    "one adult, no age": {"people": {"a": p(None)}, "benunits": {"f": FAM}},
    "one person aged 17": {"people": {"a": p(17)}, "benunits": {"f": FAM}},
    "one person aged 17 then 18": {"people": {"a": {"age": {2025: 17, 2026: 18}}}, "benunits": {"f": FAM}},
    "lone parent, child 18 at school": {"people": {"a": p(45), "b": p(18, current_education="UPPER_SECONDARY")}, "benunits": {"f": FAM}},
    "two adults, no marker": {"people": {"a": p(), "b": p()}, "benunits": {"f": FAM}},
    "two adults, no marker, one home": {"people": {"a": p(), "b": p()}, "benunits": {"f": FAM}, "households": {"h": {"members": ["a", "b"]}}},
    "two adults, roles entered": {"people": {"a": p(is_claimant_or_partner=True), "b": p(is_claimant_or_partner=True)}, "benunits": {"f": FAM}},
    "couple and child": {"people": {"a": p(), "b": p(28), "c": p(3)}, "benunits": {"f": {"is_couple": {Y: True}}}},
    "couple, is_married": {"people": {"a": p(), "b": p(28)}, "benunits": {"f": {"is_married": {Y: True}}}},
    "couple, string year": {"people": {"a": {"age": {"2025": 30}}, "b": {"age": {"2025": 31}}}, "benunits": {"f": {"is_couple": {"2025": True}}}},
    "couple reversed": {"people": {"b": p(28), "a": p()}, "benunits": {"f": {"relation_type": {Y: "COUPLE"}}}},
    "home empty, two families": {"people": {"a": p(), "b": p(50)}, "benunits": {"f": {"members": ["a"]}, "g": {"members": ["b"]}}, "households": {"h": {"council_tax": {Y: 2000}}}},
    "home and family both empty, one adult": {"people": {"a": p()}, "benunits": {"f": {}}, "households": {"h": {"rent": {Y: 6000}}}},
    "home and family both empty, two adults": {"people": {"a": p(), "b": p()}, "benunits": {"f": {}}, "households": {"h": {}}},
    "households is an empty dict": {"people": {"a": p()}, "benunits": {"f": FAM}, "households": {}},
    "number keys": {"people": {1: p(), 2: p(5)}, "benunits": {"f": {}}, "households": {"h": {"members": [1, 2]}}},
    "members is a string": {"people": {"a": p(), "b": p(5)}, "benunits": {"f": {}}, "households": {"h": {"members": "a"}}},
    "members None": {"people": {"a": p()}, "benunits": {"f": {"members": None}}},
    "axes": {"people": {"a": p()}, "benunits": {"f": FAM}, "axes": [[{"name": "employment_income", "min": 0, "max": 20000, "count": 3, "period": Y}]]},
    "age plain number": {"people": {"a": {"age": 30}}, "benunits": {"f": {}}},
    "only people": {"people": {"a": p(), "b": p()}},
}


def test_chosen():
    rows = []
    for name, situation in CASES.items():
        before = copy.deepcopy(situation)
        try:
            sim = Simulation(situation=situation)
            res = {}
            for kind in ("benunit", "household"):
                pop = sim.populations[kind]
                res[kind] = dict(zip(map(str, pop.ids), pop.nb_persons().tolist()))
            for v in ("esa_income", "housing_benefit", "benunit_weight", "universal_credit", "household_net_income"):
                res[v] = np.round(np.asarray(sim.calculate(v, Y)).astype(float), 2).tolist()
            res["untouched"] = situation == before
        except Exception as e:
            res = f"{type(e).__name__}: {str(e)[:160]}"
        rows.append(f"CASE {name} | {res}")
    pytest.fail("chosen 3635\n" + "\n".join(rows), pytrace=False)


DOCS = '''
{"people": {"sarah": {"age": {"2025": 35}, "employment_income": {"2025": 30000}}, "tom": {"age": {"2025": 33}}},
 "benunits": {"sarah_unit": {"members": ["sarah"]}, "tom_unit": {"members": ["tom"]}},
 "households": {"home": {"members": ["sarah", "tom"]}}}
'''


def test_docs_example():
    import ast
    sim = Simulation(situation=ast.literal_eval(DOCS.strip()))
    assert sim.populations["benunit"].nb_persons().tolist() == [1, 1]
    assert sim.populations["household"].nb_persons().tolist() == [2]
