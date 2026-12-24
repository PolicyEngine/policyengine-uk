"""Throwaway look at households for the check of 2823. Prints by failing."""

import json
import textwrap

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
CHANGE = "employer_ni_fixed_employer_cost_change"
RATE = "gov.hmrc.national_insurance.class_1.employer_scale[1].rate"
UC = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2026-01-01.2100-12-31": 0.5}}
UP = {RATE: {"2026-01-01.2100-12-31": 0.16}}
NAMES = [CHANGE, "employment_income", "ni_class_1a", "baseline_employer_cost", "employer_cost", "household_net_income"]


def sit(year, *people):
    names = [f"p{i}" for i in range(len(people))]
    return {
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
        "benunits": {f"b{n}": {"members": [n]} for n in names},
        "households": {"h": {"members": names}},
    }


def look(sim, year, names=NAMES):
    out = {}
    for n in names:
        try:
            out[n] = [round(float(x), 2) for x in np.asarray(sim.calculate(n, year))]
        except Exception as e:
            out[n] = f"{type(e).__name__}: {str(e)[:90]}"
    return out


CAR = dict(age=40, employment_income_before_lsr=80_000, company_car_list_price=0, company_car_co2_emissions=120)


def apprentice():
    class is_apprentice(Variable):
        entity = Person
        definition_period = YEAR
        value_type = bool
        label = "x"

        def formula(person, period, parameters):
            return person("age", period) > 0

    class reform(Reform):
        def apply(self):
            self.update_variable(is_apprentice)

    return reform


def report_car():
    s = Simulation(situation=sit(2026, CAR))
    s.set_input("company_car_list_price", 2026, [40_000])
    return look(s, 2026)


def report_apprentice(extra=()):
    p = dict(age=23, employment_income_before_lsr=40_000, company_car_list_price=50_000, company_car_fuel_type="ELECTRIC")
    return look(Simulation(situation=sit(2030, p), reform=(apprentice(), *extra)), 2030)


def same_charge_then_car(reform=None):
    s = Simulation(situation=sit(2026, {**CAR, "company_car_list_price": 40_000}), reform=reform)
    s.set_input("ni_class_1a", 2026, s.baseline.calculate("ni_class_1a", 2026))
    s.set_input("company_car_list_price", 2026, [50_000])
    return look(s, 2026)


def read_only_baseline():
    s = Simulation(situation=sit(2026, CAR))
    s.baseline.make_read_only()
    s.set_input("company_car_list_price", 2026, [40_000])
    return look(s, 2026)


def deleted_under_formula():
    p = dict(age=23, employment_income_before_lsr=40_000, is_apprentice=True)
    s = Simulation(situation=sit(2030, p), reform=apprentice())
    s.delete_arrays("is_apprentice")
    return look(s, 2030)


def edited_earlier_under_formula():
    p = dict(age=23, employment_income_before_lsr=40_000, is_apprentice=True)
    s = Simulation(situation=sit(2029, p), reform=apprentice())
    s.set_input("is_apprentice", 2029, [False])
    return look(s, 2030)


def rebuilt(reform, before, after):
    s = Simulation(situation=sit(2026, *[CAR] * before), reform=reform)
    new = {k: v for k, v in CAR.items() if k != "company_car_list_price"}
    s.build_from_situation(sit(2026, *[{**new, "age": 30 + i} for i in range(after)]))
    return look(s, 2026)


def runs():
    s = Simulation(situation=sit(2026, CAR), reform=UP)
    s.set_input("company_car_list_price", 2026, [40_000])
    with s.count_calculations() as counts:
        s.calculate("household_net_income", 2026)
    d = counts.to_dict()["formulas"]
    return [(r["branch"], r["calculations"], {k: v for k, v in r.items() if "run" in k or "time" in k}) for r in d if r["variable"] == CHANGE]


LOOKS = {
    "report_car": report_car,
    "report_apprentice": report_apprentice,
    "report_apprentice_rise": lambda: report_apprentice((COMPANY_CAR_TAX_RISE_2030,)),
    "same_charge_then_car": same_charge_then_car,
    "same_charge_then_car_uc": lambda: same_charge_then_car(UC),
    "read_only_baseline": read_only_baseline,
    "deleted_under_formula": deleted_under_formula,
    "edited_earlier_under_formula": edited_earlier_under_formula,
    "rebuilt_uc_1_2": lambda: rebuilt(UC, 1, 2),
    "rebuilt_uc_2_3": lambda: rebuilt(UC, 2, 3),
    "rebuilt_up_1_2": lambda: rebuilt(UP, 1, 2),
    "rebuilt_up_2_3": lambda: rebuilt(UP, 2, 3),
    "rebuilt_none_2_3": lambda: rebuilt(None, 2, 3),
    "rebuilt_up_2_2": lambda: rebuilt(UP, 2, 2),
    "runs": runs,
}


def test_look():
    lines = []
    for name, f in LOOKS.items():
        try:
            lines.append(f"LOOK {name}: {json.dumps(f(), default=str)}")
        except Exception as e:
            lines.append(f"LOOK {name}: RAISED {type(e).__name__}: {str(e)[:200]}")
    pytest.fail("\n" + "\n".join(x for l in lines for x in textwrap.wrap(l, 360)))
