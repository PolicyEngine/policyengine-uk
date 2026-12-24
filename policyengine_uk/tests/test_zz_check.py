import numpy as np
import pytest
from policyengine_core.parameters import Parameter, ParameterNode

from policyengine_uk import Simulation
from policyengine_uk import tax_benefit_system as t
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.economic_assumptions import (
    create_economic_assumption_indices as m,
)

CPI = [0.022, 0.035, 0.043, 0.027, 0.023, 0.011, 0.001, 0.011, 0.028, 0.023, 0.017, 0.006, 0.04]
RPI = [0.018, 0.008, 0.016, 0.007, 0.047, 0.006, 0.020, 0.024, 0.032, 0.026, 0.022, 0.003, 0.059]
G = "gov.economic_assumptions.yoy_growth.obr."
KEEP = dict(m.INDEX_BASES)


def raw(old, edits):
    tree = t.statutory_parameters()
    obr = tree.gov.economic_assumptions.yoy_growth.obr
    if old:
        for s, v in (("consumer_price_index", CPI), ("rpi", RPI)):
            for i, x in enumerate(v):
                (e,) = [e for e in getattr(obr, s).values_list if e.instant_str == f"{2009 + i}-01-01"]
                e.value = x
    for s, d in edits.items():
        for y, x in d.items():
            (e,) = [e for e in getattr(obr, s).values_list if e.instant_str == f"{y}-01-01"]
            e.value = x
    return tree


def leaves(old, edits):
    if old:
        m.INDEX_BASES.clear()
    try:
        out, _ = t.process_parameter_tree(raw(old, edits))
    finally:
        m.INDEX_BASES.update(KEEP)
    return {
        p.name: p
        for k, c in out.children.items()
        if k != "baseline" and isinstance(c, ParameterNode)
        for p in c.get_descendants()
        if isinstance(p, Parameter)
    }


def sim(old, situation, changes=None):
    c = dict(changes or {})
    if old:
        m.INDEX_BASES.clear()
        for s, v in (("consumer_price_index", CPI), ("rpi", RPI)):
            c.setdefault(G + s, {**{f"{2009 + i}-01-01.{2009 + i}-12-31": x for i, x in enumerate(v)}, **{}})
    try:
        s = Simulation(situation=situation, scenario=Scenario(parameter_changes=c) if c else None)
        s.tax_benefit_system.parameters
        return s
    finally:
        m.INDEX_BASES.update(KEEP)


def people(year, persons, household=None, region="LONDON"):
    names = list(persons)
    return {
        "people": {n: {"age": {year: 70}, **p} for n, p in persons.items()},
        "benunits": {f"b{n}": {"members": [n]} for n in names},
        "households": {"h": {"members": names, "region": {year: region}, **(household or {})}},
    }


def both(situation, calls, changes=None):
    out = []
    for old in (True, False):
        s = sim(old, situation, changes)
        out.append([np.round(np.asarray(s.calculate(v, y), dtype=float), 4).tolist() for v, y in calls])
    return "\n".join(f"  {c} main {x} fix {y}" for c, x, y in zip(calls, *out))


def test_pensions():
    S = {
        "e18": {"private_pension_income": {2018: 10_000}},
        "e20": {"private_pension_income": {2020: 10_000}},
        "e21": {"private_pension_income": {2021: 10_000}},
        "e22": {"private_pension_income": {2022: 10_000}},
        "zero": {"private_pension_income": {2021: 0}},
        "neg": {"private_pension_income": {2021: -500}},
    }
    r = [n + "\n" + both(people(2021, {n: p}), [("private_pension_income", y) for y in (2021, 2022, 2025)]) for n, p in S.items()]
    r.append("together\n" + both(people(2021, S | {"none": {}}), [("private_pension_income", y) for y in (2022, 2029)]))
    pytest.fail(" ;; ".join(r).replace("\n", " | "))


def test_hb_band():
    r = []
    for x in (0, 20_664.59, 20_664.61, 20_664.62, 20_664.64):
        p = {"housing_benefit_individual_non_dep_deduction_eligible": {2029: True}, "age": {2029: 30}, "housing_benefit_non_dep_gross_income": {2029: x}, "weekly_hours": {2029: 20}, "universal_credit_pre_benefit_cap": {2029: 0}}
        s = people(2029, {"a": p})
        s["benunits"]["ba"].update({k: {2029: 0} for k in ("child_tax_credit", "working_tax_credit", "child_benefit")})
        s["people"]["a"].pop("universal_credit_pre_benefit_cap")
        s["benunits"]["ba"]["universal_credit_pre_benefit_cap"] = {2029: 0}
        r.append(f"{x}\n" + both(s, [("household_benefits_individual_non_dep_deduction", 2029)]))
    pytest.fail(" ;; ".join(r).replace("\n", " | "))


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_nations(region):
    s = people(2027, {"w": {"age": {2027: 35}, "employment_income": {2027: 60_000}, "student_loan_plan": {2027: "PLAN_2"}}, "k": {"age": {2027: 3}}, "p": {"private_pension_income": {2027: 9_000}}}, None, region)
    pytest.fail(both(s, [(v, y) for y in (2027, 2029, 2035) for v in ("income_tax", "student_loan_repayment", "household_net_income")]).replace("\n", " | "))


def test_uc_couple():
    from policyengine_uk.tests import test_uc_tax_free_childcare_choice as u

    s = Simulation(situation=u.situation(u.couple_with_childcare(58_000.0, **u.DEDUCTION)))
    b = s.get_branch("reformed")
    b.apply_reform(u.TAPER_CUT)
    b.drop_computed_arrays()
    pytest.fail(str({v: b.calculate(v, u.YEAR).tolist() for v in ("household_net_income", "extended_childcare_entitlement", "universal_childcare_entitlement")}))
