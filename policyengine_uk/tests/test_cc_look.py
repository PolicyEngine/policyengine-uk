"""Throwaway look at households, not for merging."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030 as RISE,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
PAY = "employment_income_before_lsr"
CAR = "company_car_list_price"
CHANGE = "employer_ni_fixed_employer_cost_change"
SHOW = [CHANGE, "employment_income", "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "household_net_income"]
Y30 = "2030-04-06.2100-12-31"
Y26 = "2026-01-01.2100-12-31"
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
LSR = "gov.simulation.labour_supply_responses."
W = {
    "age": 40,
    PAY: 40_000,
    CAR: 50_000,
    "company_car_co2_emissions": 0,
    "company_car_fuel_type": "ELECTRIC",
}


def hh(*people, year=2030, region="LONDON"):
    names = [f"p{i}" for i in range(len(people))]
    return {
        "people": {n: {k: {year: v} for k, v in p.items() if v is not None} for n, p in zip(names, people)},
        "benunits": {f"b{n}": {"members": [n]} for n in names},
        "households": {f"h{n}": {"members": [n], "region": {year: region}} for n in names},
    }


def without(*names):
    class reform(Reform):
        def apply(self):
            for name in names:
                self.neutralize_variable(name)

    return reform


def defining(name, function, kind=float):
    def formula(person, period, parameters):
        return function(person, period)

    attributes = dict(entity=Person, definition_period=YEAR, value_type=kind, label=name, formula=formula)

    class reform(Reform):
        def apply(self):
            self.update_variable(type(name, (Variable,), attributes))

    return reform


def show(simulation, year=2030, names=SHOW):
    out = []
    for name in names:
        values = np.asarray(simulation.calculate(name, year), dtype=float)
        out.append("/".join(f"{v:.2f}" for v in values))
    return " ".join(out)


def table(cases):
    lines = []
    for label, make in cases.items():
        try:
            lines.append(f"{label}: {make()}")
        except Exception as error:
            lines.append(f"{label}: RAISED {type(error).__name__}: {str(error)[:150]}")
    pytest.fail("LOOK\n" + "\n".join(lines), pytrace=False)


def pay_share(name, share):
    return defining(name, lambda person, period: person("employment_income", period) * share)


TENTH = pay_share("benefits_in_kind", 0.1)
PENSION = pay_share("employer_pension_contributions", 0.03)
SMP = pay_share("statutory_maternity_pay", 0.1)
NO_CAR = {**W, CAR: 0}


MORE = SHOW + ["ni_class_1a", "ni_employer", "marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "income_tax", "gov_balance", "universal_credit"]


def compare(one, other, year=2030, names=MORE):
    bad = []
    for name in names:
        a = np.asarray(one.calculate(name, year), dtype=float)
        b = np.asarray(other.calculate(name, year), dtype=float)
        if not np.array_equal(a, b):
            bad.append(f"{name} {a} {b}")
    return "SAME" if not bad else "DIFFERENT " + "; ".join(bad)



import hashlib

NAMES = ["employment_income", CHANGE, "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "ni_employer", "income_tax", "household_net_income", "gov_balance", "salary_sacrifice_pension_ni_excess"]


def drawn(year, n=150, cars=False):
    r = np.random.default_rng(year)
    pay = np.round(np.where(r.random(n) < 0.1, 0, r.gamma(2, 17_000, n)), 2)
    ages = r.integers(16, 80, n)
    out = []
    for i in range(n):
        p = {"age": int(ages[i]), PAY: float(pay[i]), "is_apprentice": bool(r.random() < 0.15)}
        if r.random() < 0.4:
            p["employer_pension_contributions"] = float(np.round(pay[i] * 0.05, 2))
        if r.random() < 0.3:
            p["pension_contributions_via_salary_sacrifice"] = float(np.round(min(pay[i] * 0.2, 9_000), 2))
        if r.random() < 0.05:
            p["statutory_maternity_pay"] = 5_000
        out.append(p)
    return out


RULES = "gov.hmrc.national_insurance.class_1."
SHARES = "gov.contrib.policyengine.employer_ni."


def test_look_draws():
    def one(year, reform, region):
        s = Simulation(situation=hh(*drawn(year), year=year, region=region), reform=reform)
        return " ".join(hashlib.sha256(np.asarray(s.calculate(n, year)).tobytes()).hexdigest()[:6] for n in NAMES)

    span = "2015-01-01.2100-12-31"
    reforms = {
        "none": None,
        "rate": {RATE: {span: 0.17}},
        "pension": {SHARES + "exempt_employer_pension_contributions": {span: False}},
        "half": {RATE: {span: 0.17}, SHARES + "employee_incidence": {span: 0.5}},
    }
    cases = {}
    for year, region in ((2017, "SCOTLAND"), (2022, "WALES"), (2026, "NORTHERN_IRELAND"), (2030, "LONDON")):
        for name, reform in reforms.items():
            cases[f"H {year} {name}"] = lambda year=year, reform=reform, region=region: one(year, reform, region)
    table(cases)


def test_look_shapes():
    def rule(rate_from_parameters=True, only_from=None):
        def formula(person, period, parameters):
            c = parameters(period).gov.hmrc.national_insurance.class_1
            return c.employer_scale.components[1].rate * np.maximum(person("ni_class_1_income", period) - 5_000, 0)

        attributes = dict(entity=Person, definition_period=YEAR, value_type=float, label="x")
        attributes[f"formula_{only_from}" if only_from else "formula"] = formula

        class reform(Reform):
            def apply(self):
                self.update_variable(type("ni_class_1_employer", (Variable,), attributes))

        return reform

    last_year = defining("benefits_in_kind", lambda person, period: person("employment_income", period.last_year) * 0.1)
    lag = lambda: Simulation(situation={**hh(NO_CAR, year=2030)}, reform=last_year)

    def lagged():
        situation = hh(NO_CAR, year=2030)
        situation["people"]["p0"][PAY][2029] = 30_000
        situation["people"]["p0"]["age"][2029] = 39
        return show(Simulation(situation=situation, reform=last_year))

    def late(name, value, reform):
        full = {**W, name: value}
        s = Simulation(situation=hh(W))
        s.set_input(name, 2030, [value])
        s.apply_reform(reform)
        return compare(s, Simulation(situation=hh(full), reform=reform)) + " " + show(s, names=[CHANGE, "baseline_employer_cost"])

    def trace():
        s = Simulation(situation=hh(NO_CAR), reform=TENTH, trace=True)
        return compare(s, Simulation(situation=hh(NO_CAR), reform=TENTH)) + " " + show(s)

    def years():
        a = Simulation(situation=hh(NO_CAR, year=2029), reform=TENTH)
        b = Simulation(situation=hh(NO_CAR, year=2029), reform=TENTH)
        first = show(a, 2031, SHOW[:4])
        show(b, 2029), show(b, 2030)
        return first + " | " + show(b, 2031, SHOW[:4])

    group = tuple({**NO_CAR, PAY: v, "age": a} for v, a in ((4_000, 40), (0, 40), (50, 15), (5_008.01, 30), (60_000, 20)))
    table(
        {
            "F1 same rule, rate 16%": lambda: show(Simulation(situation=hh(W), reform=(rule(), {RATE: {Y30: 0.16}}))),
            "F1 rate 16% alone": lambda: show(Simulation(situation=hh(W), reform={RATE: {Y30: 0.16}})),
            "F2 new formula from 2031, read 2030": lambda: show(Simulation(situation=hh(W), reform=rule(only_from=2031))),
            "F4 liability neutralized": lambda: show(Simulation(situation=hh(W), reform=without("ni_class_1_secondary_liable"))),
            "F5 late pension, then gone": lambda: late("employer_pension_contributions", 3_000, without("employer_pension_contributions")),
            "F6 late sacrifice, then gone, rise": lambda: late("pension_contributions_via_salary_sacrifice", 9_000, (without("pension_contributions_via_salary_sacrifice"), RISE)),
            "F7 late sacrifice, car gone": lambda: late("pension_contributions_via_salary_sacrifice", 9_000, without(CAR)),
            "F8 tenth, five people": lambda: show(Simulation(situation=hh(*group), reform=TENTH)),
            "F9 traced": trace,
            "F10 years": years,
            "F13 tenth of last year's pay": lagged,
            "F14 the same, no pay entered for 2029": lambda: show(lag()),
            "F15 class 1 gone, five people": lambda: show(Simulation(situation=hh(*group), reform=without("ni_class_1_employer"))),
            "F16 mtr, tenth": lambda: show(Simulation(situation=hh(NO_CAR), reform=TENTH), names=["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost"]),
            "F17 mtr, class 1 gone": lambda: show(Simulation(situation=hh(W), reform=without("ni_class_1_employer")), names=["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost"]),
            "F18 mtr, current law": lambda: show(Simulation(situation=hh(W)), names=["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost"]),
        }
    )
