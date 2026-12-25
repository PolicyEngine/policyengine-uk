"""Throwaway look: which entered amounts, equal to the model's own, move a result."""
import warnings
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
NAMES = sorted(
    n for n, v in SYSTEM.variables.items()
    if v.entity.key == "person" and v.value_type is float and not v.is_input_variable()
    and ("/hmrc/" in str(getattr(v, "baseline_variable", None) or "") or v.__module__.startswith("policyengine_uk") or True)
    and any(k in (__import__("inspect").getsourcefile(type(v)) or "") for k in ("/hmrc/", "employment_benefits"))
)
CHILDREN = [
    {"employment_income": 12_000, "statutory_sick_pay": 1_000},
    {"employment_income": 12_000, "esa_contrib_reported": 2_000},
    {"employment_income": 9_000, "savings_interest_income": 7_000, "esa_contrib_reported": 2_000, "statutory_sick_pay": 700, "employee_pension_contributions": 300},
    {"self_employment_income": 13_000, "statutory_sick_pay": 1_500, "loss_relief": 200},
    {"employment_income": 14_000, "dividend_income": 2_000, "statutory_sick_pay": 900, "property_income": 1_800},
]
YEAR = 2026
OUT = ("student_support_child_net_income", "student_support_dependants_income", "parents_learning_allowance", "adult_dependants_grant", "student_support_contribution")

def build():
    people, bu, hh = {}, {}, {}
    for i, c in enumerate(CHILDREN):
        ns = [f"s{i}", f"p{i}", f"c{i}"]
        people[ns[0]] = {"age": 40, "is_parent": True, "current_education": "TERTIARY", "savings_interest_income": 40_000}
        people[ns[1]] = {"age": 41, "is_parent": True, "self_employment_income": 3_000 + i, "loss_relief": 1_000, "employment_income": 500}
        people[ns[2]] = {"age": 17, "current_education": "UPPER_SECONDARY", **c}
        bu[f"b{i}"] = {"members": ns}
        hh[f"h{i}"] = {"members": ns, "region": {YEAR: "LONDON"}}
    people = {k: {n: {YEAR: x} for n, x in v.items()} for k, v in people.items()}
    return Simulation(situation={"people": people, "benunits": bu, "households": hh})

BASE = build()
WANT = {o: np.asarray(BASE.calculate(o, YEAR)).copy() for o in OUT}
print({k: v.round(2).tolist() for k, v in WANT.items()})

@pytest.mark.parametrize("name", NAMES)
def test_entered(name):
    value = np.asarray(BASE.calculate(name, YEAR))
    s = build()
    s.set_input(name, YEAR, value)
    bad = {}
    for o in OUT:
        got = np.asarray(s.calculate(o, YEAR))
        if np.abs(got - WANT[o]).max() > 0.02:
            bad[o] = (WANT[o].round(2).tolist(), got.round(2).tolist())
    assert not bad, f"MOVED {name} {bad}"
