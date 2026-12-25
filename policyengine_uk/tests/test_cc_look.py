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


def test_look_fix():
    share = "gov.contrib.policyengine.employer_ni.employee_incidence"

    def against(reform, base, people=(W,), year=2030):
        s = Simulation(situation=hh(*people, year=year), reform=reform)
        s.baseline = Simulation(situation=hh(*people, year=year), reform=base)
        return show(s, year)

    def rebuilt(reform, first=NO_CAR):
        s = Simulation(situation=hh(first), reform=reform)
        s.build_from_situation(hh(first, {**first, PAY: 30_000}))
        return show(s)

    def half():
        s = Simulation(dataset=data([50_000, 50_000, 0]), reform=(PENSION, RISE, {share: {Y30: 0.5}}))
        return show(s, names=[CHANGE, "employer_ni_response_consumer_incidence"])

    last_year = defining("benefits_in_kind", lambda person, period: person("employment_income", period.last_year) * 0.1)

    def lagged():
        situation = hh(NO_CAR, year=2030)
        situation["people"]["p0"][PAY][2029] = 30_000
        situation["people"]["p0"]["age"][2029] = 39
        s = Simulation(situation=situation, reform=last_year)
        return show(s) + " " + show(s, names=["ni_class_1a", "benefits_in_kind"]) + " 2029: " + show(s, 2029, [CHANGE, "employment_income"])

    apprentice = defining("is_apprentice", lambda p, t: p("employment_income", t) < 1, bool)
    one = lambda reform, person=W, year=2030: show(Simulation(situation=hh(person, year=year), reform=reform), year)
    table(
        {
            "S1 pension 3% of pay alone": lambda: one(PENSION),
            "S2 pension 3% of pay and car rise": lambda: one((PENSION, RISE)),
            "S3 pension 3% and rate rise": lambda: one((PENSION, {RATE: {Y30: 0.16}})),
            "S4 SMP share and car rise": lambda: one((SMP, RISE)),
            "S5 pension 3% and price neutralized": lambda: one((PENSION, without(CAR))),
            "S6 pension 3% and class 1 neutralized": lambda: one((PENSION, without("ni_class_1_employer"))),
            "S7 pension 3% and tenth": lambda: one((PENSION, TENTH), NO_CAR),
            "S8 Wales-like, 19, pension, rise": lambda: one((PENSION, RISE), {**W, "age": 19}),
            "S9 pension neutralized, rise": lambda: one((without("employer_pension_contributions"), RISE), {**W, "employer_pension_contributions": 2_000}),
            "R tenth 2026": lambda: one(TENTH, NO_CAR, 2026),
            "B1 tenth both sides": lambda: against(TENTH, TENTH, (NO_CAR,)),
            "B2 tenth both sides, rate rise": lambda: against((TENTH, {RATE: {Y30: 0.16}}), TENTH, (NO_CAR,)),
            "B4 tenth, rebuilt with 2 people": lambda: rebuilt(TENTH),
            "B5 pay-dep. apprentice, rebuilt": lambda: rebuilt(apprentice),
            "E13 pension 3%, rise, half": half,
            "F13 the same, £30,000 entered for 2029": lagged,
            "F14 tenth of last year's pay": lambda: one(last_year, NO_CAR),
        }
    )
