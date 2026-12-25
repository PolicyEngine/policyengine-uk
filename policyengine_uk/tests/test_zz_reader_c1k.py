"""Throwaway reader table: which partner holds the carer benefit. Not for merging.

zz_main_award.py and zz_main_element.py are main's files. The test runs each
home under them and under this commit's own rules."""

import hashlib
import importlib.util
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation

ELEMENT = "uc_carer_element_included_for_claimant"
LIMIT = "limit_carer_benefit_to_one_partner"


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AWARD, ELEM = load("zz_main_award"), load("zz_main_element")


@contextmanager
def as_main(sim, on):
    undo = []
    if on:
        variables = sim.tax_benefit_system.variables
        spaces = [vars(m) for n, m in list(sys.modules.items()) if n.startswith("policyengine_uk.") and hasattr(m, LIMIT)]
        for v in variables.values():
            spaces += [f.__globals__ for f in v.formulas.values() if LIMIT in getattr(f, "__globals__", {})]
        for s in spaces:
            if s[LIMIT] is not getattr(AWARD, LIMIT):
                undo.append((s, LIMIT, s[LIMIT]))
                s[LIMIT] = getattr(AWARD, LIMIT)
        formulas = variables[ELEMENT].formulas
        key = list(formulas)[0]
        undo.append((formulas, key, formulas[key]))
        formulas[key] = getattr(ELEM, ELEMENT).formula
        assert len(undo) >= 4, len(undo)
    try:
        yield
    finally:
        for s, k, old in undo:
            s[k] = old


OUT = ["household_net_income", "universal_credit", "uc_carer_element", "extended_childcare_entitlement", "household_tax", "carers_allowance", "carer_support_payment", "uc_limited_capability_for_WRA"]


def one(label, elder, younger, year=2026, region="NORTH_WEST", head=None, kids=(), claims=True, group=None, rent=0):
    lines = []
    for main in (True, False):
        for rev in (0, 1):
            carer = dict(care_hours=35, would_claim_carers_allowance=True)
            people = [("elder", {**carer, **elder}), ("younger", {**carer, **younger})] + [(f"kid{n}", dict(k)) for n, k in enumerate(kids)]
            if head:
                people = [(n, {**f, (group or "is_benunit_head"): n == head}) for n, f in people]
            if kids:
                people = [(n, {**f, "is_claimant_or_partner": not n.startswith("kid")}) for n, f in people]
            people = people[::-1] if rev else people
            s = {"people": {n: {k: {year: v} for k, v in f.items()} for n, f in people},
                 "benunits": {"u": {"members": [n for n, _ in people], "would_claim_uc": {year: claims}}},
                 "households": {"h": {"members": [n for n, _ in people], "region": {year: region}, "rent": {year: rent}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}}}
            sim = Simulation(situation=s)
            with as_main(sim, main):
                v = {o: np.asarray(sim.calculate(o, year), dtype=float) for o in OUT}
            hold = {n: round(float(v["carers_allowance"][j] + v["carer_support_payment"][j]), 2) for j, (n, _) in enumerate(people)}
            lines.append(f"{v[OUT[0]][0]:.2f} uc{v[OUT[1]][0]:.2f} ce{v[OUT[2]][0]:.2f} cc{v[OUT[3]].sum():.2f} tax{v[OUT[4]][0]:.2f} CA e{hold['elder']} y{hold['younger']}")
    a, b = sorted(set(lines[:2])), sorted(set(lines[2:]))
    return f"{label}\n    main   {' // '.join(a)}\n    branch {' // '.join(b)}"


def test_cases():
    lim = dict(is_disabled_for_benefits=True)
    sp = dict(age=70, state_pension=9000)
    out = []
    for name, x in (("", {}), (" and disabled", lim)):
        out += [
            one(f"1 elder 70 SP+20k, head 60{name}", {**sp, "private_pension_income": 20000}, {"age": 60, **x}, head="younger"),
            one(f"2 elder 70 SP, head 60{name}", sp, {"age": 60, **x}, head="younger"),
            one(f"3 same Scotland{name}", sp, {"age": 60, **x}, head="younger", region="SCOTLAND"),
            one(f"4 elder 58 contributory ESA, head 50{name}", dict(age=58, esa_contrib=7000), {"age": 50, **x}, head="younger"),
            one(f"5 elder 58 pension 30k, head 50{name}", dict(age=58, private_pension_income=30000), {"age": 50, **x}, head="younger"),
        ]
    young = dict(age=60, esa_contrib=7000)
    out += [
        one("6 no head stated: elder 62 disabled, younger 60 pension 30k", {"age": 62, **lim}, dict(age=60, private_pension_income=30000)),
        one("7 no head stated: elder 62 disabled, younger 60 contributory ESA", {"age": 62, **lim}, young),
        one("8 no head stated: both 60, one earns 5000, the other contributory ESA", dict(age=60, employment_income_before_lsr=5000, hours_worked=400), young),
        one("9 head 60 pay 10590 no children, elder 70 SP+20k", {**sp, "private_pension_income": 20000}, dict(age=60, employment_income_before_lsr=10590, hours_worked=830), head="younger"),
        one("10 apprentice head 20 pay 9000 no children, elder 22 pension-free, ESA", dict(age=22, esa_contrib=7000), dict(age=20, employment_income_before_lsr=9000, hours_worked=900, qualifies_for_apprentice_minimum_wage=True), head="younger"),
        one("11 head 35 disabled on UC, partner 36, child 8 disabled", dict(age=36), {"age": 35, **lim}, head="younger", kids=[dict(age=8, dla_sc_category="HIGHER")], rent=6000),
        one("12 as 1 in 2016", {**sp, "private_pension_income": 20000}, {"age": 60, **lim}, head="younger", year=2016),
        one("13 as 1 in Northern Ireland 2024", {**sp, "private_pension_income": 20000}, {"age": 60, **lim}, head="younger", year=2024, region="NORTHERN_IRELAND"),
        one("14 as 1, elder is the disabled head, younger none", {**sp, "private_pension_income": 20000, **lim}, dict(age=60), head="elder"),
    ]
    pytest.fail("CASES\n" + "\n".join(out), pytrace=False)
