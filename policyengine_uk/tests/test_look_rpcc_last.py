import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030 as RISE,
)

PAY = "employment_income_before_lsr"
CHANGE = "employer_ni_fixed_employer_cost_change"
SPAN = "2015-01-01.2100-12-31"
RATE = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {SPAN: 0.16}}
LSR = {
    "gov.simulation.labour_supply_responses.income_elasticity": {SPAN: -0.05},
    "gov.simulation.labour_supply_responses.substitution_elasticity": {SPAN: 0.1},
}
HALF = {"gov.contrib.policyengine.employer_ni.employee_incidence": {SPAN: 0.5}}
CAR = {
    "company_car_list_price": 50_000,
    "company_car_co2_emissions": 0,
    "company_car_fuel_type": "ELECTRIC",
}


def defining(name, function, kind=float):
    def formula(person, period, parameters):
        return function(person, period)

    attributes = dict(
        entity=Person, definition_period=YEAR, value_type=kind, label=name, formula=formula
    )

    class reform(Reform):
        def apply(self):
            self.update_variable(type(name, (Variable,), attributes))

    return reform


def without(name):
    class reform(Reform):
        def apply(self):
            self.neutralize_variable(name)

    return reform


def pay_of(person, period):
    return person("employment_income", period)


def home(year, *people):
    s = {
        "people": {
            f"p{i}": {
                k: (x if isinstance(x, dict) else {year: x}) for k, x in p.items()
            }
            for i, p in enumerate(people)
        }
    }
    names = list(s["people"])
    s["benunits"] = {"b": {"members": names}}
    s["households"] = {"h": {"members": names, "region": {year: "LONDON"}}}
    return s


TENTH = defining("benefits_in_kind", lambda p, t: pay_of(p, t) * 0.1)
LAST = defining("benefits_in_kind", lambda p, t: pay_of(p, t.last_year) * 0.1)
ONE = {"age": 40, PAY: 40_000}
OUT = [CHANGE, "employment_income", "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "ni_employer", "household_net_income"]


def show(name, year, people, reform, first=(), names=OUT):
    try:
        sim = Simulation(situation=home(year, *people), reform=reform)
        for n, y in first:
            sim.calculate(n, y)
        return f"{name}: " + " | ".join(
            ",".join(f"{float(x):.2f}" for x in sim.calculate(n, year)) for n in names
        )
    except Exception as e:
        return f"{name}: {type(e).__name__} {str(e).splitlines()[0][:90] if str(e) else ''}"


def both(p, t):
    return p("employment_income", t)



DRIVER = {**ONE, **CAR}
C1 = "gov.hmrc.national_insurance.class_1a.percentage_2022_23."
MNI = "gov.hmrc.national_insurance."
HIST = {**DRIVER, PAY: {2028: 30_000, 2029: 30_000, 2030: 40_000}}


def share(name, f):
    return defining(name, f)


CAP = {MNI + "salary_sacrifice_pension_cap": {SPAN: 10_000}}
SS = "pension_contributions_via_salary_sacrifice"
TRIO = [{**DRIVER, SS: 5_000}, DRIVER, {**ONE, SS: 5_000}]
CASES = {
    "cap": (2030, TRIO, CAP),
    "rise": (2030, TRIO, RISE),
    "cap and rise": (2030, TRIO, {**CAP, **RISE}),
    "cap and rate": (2030, TRIO, {**CAP, **RATE}),
    "benefit from employer cost last year": (2030, [HIST], share("benefits_in_kind", lambda p, t: p("employer_cost", t.last_year) * 0.1)),
    "benefit from employer ni": (2030, [ONE], share("benefits_in_kind", lambda p, t: p("ni_employer", t) * 0.1)),
    "c1 earnings two years back": (2030, [HIST], share("ni_class_1_income", lambda p, t: pay_of(p, t.last_year.last_year))),
    "benefit next year": (2029, [{**ONE, PAY: {2029: 30_000}}], share("benefits_in_kind", lambda p, t: pay_of(p, t.offset(1)) * 0.1)),
    "benefit from change": (2030, [ONE], share("benefits_in_kind", lambda p, t: p(CHANGE, t) + 1_000)),
}


def test_last():
    lines = [show(n, *c) for n, c in CASES.items()]
    pytest.fail("\n".join(lines), pytrace=False)
