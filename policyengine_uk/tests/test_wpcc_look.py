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




def data(price, pay=(40_000, 80_000, 60_000)):
    n = len(price)
    ids = list(range(1, n + 1))
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {"person_id": ids, "person_benunit_id": ids, "person_household_id": ids, "age": [40, 45, 50], "employment_income": pay, CAR: price, "company_car_co2_emissions": [0] * n}
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": [2, 3, 4],
                "region": ["LONDON", "WALES", "SCOTLAND"],
                "council_tax": [0] * n,
                "tenure_type": ["OWNED_OUTRIGHT"] * n,
                "rent": [0] * n,
                "corporate_wealth": [10_000, 60_000, 30_000],
                "food_and_non_alcoholic_beverages_consumption": [3_000, 8_000, 5_000],
            }
        ),
        fiscal_year=2030,
    )


def lag(years, name="benefits_in_kind", share=0.1):
    def value(person, period):
        for _ in range(years):
            period = period.last_year
        return person("employment_income", period) * share

    return defining(name, value)


def test_look_more():
    from policyengine_uk.scenarios.company_car_tax_rise_2030 import COMPANY_CAR_TAX_RISE_2030

    def years(reform, pays, person=NO_CAR, year=2030):
        situation = hh(person, year=year)
        for y, pay in pays.items():
            situation["people"]["p0"][PAY][y] = pay
            situation["people"]["p0"]["age"][y] = 40
        s = Simulation(situation=situation, reform=reform)
        return show(s, year) + " last: " + show(s, year - 1, [CHANGE, "employment_income"])

    one = lambda reform, person=W, year=2030: show(Simulation(situation=hh(person, year=year), reform=reform), year)
    past = {2029: 30_000, 2028: 30_000, 2027: 30_000}
    table(
        {
            "L1 last year's, three years of pay": lambda: years(lag(1), past),
            "L2 two years back": lambda: years(lag(2), past),
            "L2b two years back, no past pay": lambda: one(lag(2), NO_CAR),
            "L0 this year's, three years of pay": lambda: years(lag(0), past),
            "L3 pension from last year's pay, car rise": lambda: years((lag(1, "employer_pension_contributions", 0.03), RISE), past, W),
            "L4 last year's, 2016": lambda: years(lag(1), {2015: 30_000}, year=2016),
            "L5 last year's, 2015": lambda: one(lag(1), NO_CAR, 2015),
            "L6 this year's, 2015": lambda: one(lag(0), NO_CAR, 2015),
            "X1 excess a tenth of pay, car rise": lambda: one((pay_share("salary_sacrifice_pension_ni_excess", 0.1), RISE)),
            "X2 SSP share 3%, 4800": lambda: one((pay_share("statutory_maternity_pay", 0.03), RISE), {**W, PAY: 4_800}),
            "X3 SMP share 3%, 4900": lambda: one((pay_share("statutory_maternity_pay", 0.03), RISE), {**W, PAY: 4_900}),
        }
    )
