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


def test_look_report():
    def late_car():
        s = Simulation(situation=hh(NO_CAR))
        s.set_input(CAR, 2030, [50_000])
        a = s.calculate("ni_class_1a", 2030)[0]
        s.apply_reform(without(CAR))
        return f"1A {a:.2f}; {show(s)}"

    table(
        {
            "R1 late car, then price neutralized": late_car,
            "R1 constructor": lambda: show(Simulation(situation=hh(W), reform=without(CAR))),
            "R2 class 1 neutralized": lambda: show(Simulation(situation=hh(W), reform=without("ni_class_1_employer"))),
            "R2 with rise": lambda: show(Simulation(situation=hh(W), reform=(without("ni_class_1_employer"), RISE))),
            "R3 tenth of pay 2026": lambda: show(Simulation(situation=hh(NO_CAR, year=2026), reform=TENTH), 2026),
            "S1 pension 3% of pay alone": lambda: show(Simulation(situation=hh(W), reform=PENSION)),
            "S2 pension 3% of pay and car rise": lambda: show(Simulation(situation=hh(W), reform=(PENSION, RISE))),
            "S3 pension 3% and rate rise": lambda: show(Simulation(situation=hh(W), reform=(PENSION, {RATE: {Y30: 0.16}}))),
            "S4 SMP share and car rise": lambda: show(Simulation(situation=hh(W), reform=(SMP, RISE))),
            "S5 pension 3% and price neutralized": lambda: show(Simulation(situation=hh(W), reform=(PENSION, without(CAR)))),
            "S6 pension 3% and class 1 neutralized": lambda: show(Simulation(situation=hh(W), reform=(PENSION, without("ni_class_1_employer")))),
        }
    )


def test_look_baselines():
    def against(reform, base, people=(W,), year=2030):
        s = Simulation(situation=hh(*people, year=year), reform=reform)
        s.baseline = Simulation(situation=hh(*people, year=year), reform=base)
        return show(s, year)

    def runtime(first, second, people=(W,)):
        s = Simulation(situation=hh(*people), reform=first)
        s.apply_reform(second)
        return show(s)

    def rebuilt(reform):
        s = Simulation(situation=hh(NO_CAR), reform=reform)
        s.build_from_situation(hh(NO_CAR, {**NO_CAR, PAY: 30_000}))
        return show(s)

    def readonly(reform):
        s = Simulation(situation=hh(W), reform=reform)
        s.make_read_only()
        return show(s)

    lsr = {LSR + "income_elasticity": {Y30: -0.05}, LSR + "substitution_elasticity": {Y30: 0.1}}
    table(
        {
            "B1 tenth both sides": lambda: against(TENTH, TENTH, (NO_CAR,)),
            "B2 tenth both sides, rate rise": lambda: against((TENTH, {RATE: {Y30: 0.16}}), TENTH, (NO_CAR,)),
            "B3 class 1 gone both sides, car rise": lambda: against((without("ni_class_1_employer"), RISE), without("ni_class_1_employer")),
            "B4 tenth, rebuilt with 2 people": lambda: rebuilt(TENTH),
            "B5 pay-dep. apprentice, rebuilt": lambda: rebuilt(defining("is_apprentice", lambda p, t: p("employment_income", t) < 1, bool)),
            "B6 read-only, tenth": lambda: readonly(TENTH),
            "B7 read-only, class 1 gone": lambda: readonly(without("ni_class_1_employer")),
            "B8 read-only, car rise": lambda: readonly(RISE),
            "B9 rise then price gone": lambda: runtime(RISE, without(CAR)),
            "C1 lsr, class 1 gone": lambda: show(Simulation(situation=hh(W), reform=(without("ni_class_1_employer"), lsr))),
            "C2 lsr, tenth": lambda: show(Simulation(situation=hh(NO_CAR), reform=(TENTH, lsr))),
            "C3 lsr, car rise": lambda: show(Simulation(situation=hh(W), reform=(RISE, lsr))),
            "C4 lsr, price gone": lambda: show(Simulation(situation=hh(W), reform=(without(CAR), lsr))),
            "C5 lsr alone": lambda: show(Simulation(situation=hh(W), reform=lsr)),
        }
    )


MORE = SHOW + ["ni_class_1a", "ni_employer", "marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "income_tax", "gov_balance", "universal_credit"]


def compare(one, other, year=2030, names=MORE):
    bad = []
    for name in names:
        a = np.asarray(one.calculate(name, year), dtype=float)
        b = np.asarray(other.calculate(name, year), dtype=float)
        if not np.array_equal(a, b):
            bad.append(f"{name} {a} {b}")
    return "SAME" if not bad else "DIFFERENT " + "; ".join(bad)


def test_look_routes():
    people = (
        {**W, "company_car_fuel_type": "PETROL", "company_car_co2_emissions": 120, "company_car_private_fuel_provided": True},
        {**W, "age": 20, PAY: 23_456.78, CAR: 21_000, "is_apprentice": True},
        {**W, "age": 15, PAY: 3_000, CAR: 9_999.99},
        {**W, "age": 70, PAY: 0},
        {**W, PAY: 130_000, CAR: None, "pension_contributions_via_salary_sacrifice": 9_000},
    )
    prices = [50_000, 21_000, 9_999.99, 50_000, 0]
    empty = tuple({**p, CAR: None} for p in people)
    gone = without(CAR)

    def whole(reform=gone, region="WALES"):
        return Simulation(situation=hh(*people, region=region), reform=reform)

    def direct():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.set_input(CAR, 2030, prices)
        s.apply_reform(gone)
        return compare(s, whole())

    def cloned():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.set_input(CAR, 2030, prices)
        c = s.clone()
        c.apply_reform(gone)
        return compare(c, whole())

    def branched():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.calculate("household_net_income", 2030)
        s.set_input(CAR, 2030, prices)
        b = s.get_branch("mine", clone_system=True)
        b.apply_reform(gone)
        return compare(b, whole()) + " | parent " + compare(s, Simulation(situation=hh(*people, region="WALES")))

    def branch_input():
        s = Simulation(situation=hh(*empty, region="WALES"))
        b = s.get_branch("mine", clone_system=True)
        b.set_input(CAR, 2030, prices)
        b.apply_reform(gone)
        return compare(b, whole())

    def reset():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.set_input(CAR, 2030, prices)
        s.calculate("ni_class_1a", 2030)
        s.apply_reform(gone)
        s.reset_calculations()
        first = compare(s, whole())
        s.drop_computed_arrays()
        return first + " | " + compare(s, whole())

    def twice():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.set_input(CAR, 2030, [1, 2, 3, 4, 5])
        s.set_input(CAR, 2030, prices)
        s.apply_reform(without("company_car_availability"))
        s.apply_reform(gone)
        return compare(s, Simulation(situation=hh(*people, region="WALES"), reform=without("company_car_availability", CAR)))

    def earlier(entered, year):
        full = [{**p} for p in people]
        s = Simulation(situation=hh(*empty, year=entered))
        s.set_input(CAR, entered, prices)
        s.apply_reform(gone)
        return compare(s, Simulation(situation=hh(*full, year=entered), reform=gone), year)

    def zero_and_negative():
        s = Simulation(situation=hh(W))
        out = []
        for price in (0, -500):
            s = Simulation(situation=hh(W))
            s.set_input(CAR, 2030, [price])
            s.apply_reform(gone)
            out.append(show(s, names=[CHANGE, "baseline_employer_cost"]))
        return "; ".join(out)

    def after_other_edit():
        s = Simulation(situation=hh(*empty, region="WALES"))
        s.set_input(CAR, 2030, prices)
        s.apply_reform(gone)
        s.calculate("employment_income", 2030)
        s.set_input(PAY, 2030, [1_000, 2_000, 3_000, 4_000, 5_000])
        other = tuple({**p, PAY: v} for p, v in zip(people, [1_000, 2_000, 3_000, 4_000, 5_000]))
        return compare(s, Simulation(situation=hh(*other, region="WALES"), reform=gone))

    table(
        {
            "D1 late then gone": direct,
            "D2 clone": cloned,
            "D3 branch with own system": branched,
            "D4 input on the branch": branch_input,
            "D5 reset, drop": reset,
            "D6 two removals": twice,
            "D7 entered 2029 read 2031": lambda: earlier(2029, 2031),
            "D8 entered 2024 read 2025": lambda: earlier(2024, 2025),
            "D9 zero, negative": zero_and_negative,
            "D10 pay changed after the reform": after_other_edit,
            "D11 values": lambda: show(whole()),
        }
    )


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


def test_look_data():
    share = "gov.contrib.policyengine.employer_ni.employee_incidence"
    channels = ["employer_ni_response_consumer_incidence", "employer_ni_response_capital_incidence"]
    weight = np.array([2, 3, 4])

    def totals(s):
        f = lambda sim, n: float((np.asarray(sim.calculate(n, 2030), dtype=float) * weight).sum())
        return (
            f"rebuilt {f(s, 'adjusted_employer_cost') - f(s, 'baseline_employer_cost'):.2f} "
            f"actual {f(s, 'employer_cost') - f(s.baseline, 'employer_cost'):.2f} "
            f"channels {f(s, channels[0]):.2f} {f(s, channels[1]):.2f} pay {f(s, CHANGE):.2f}"
        )

    cars = [50_000, 50_000, 0]

    def run(*parts, incidence=0, cls=Simulation):
        return totals(cls(dataset=data(cars), reform=(*parts, {share: {Y30: incidence}})))

    def late(incidence):
        s = Simulation(dataset=data([0, 0, 0]), reform={share: {Y30: incidence}})
        s.set_input(CAR, 2030, cars)
        s.apply_reform(without(CAR))
        return totals(s)

    table(
        {
            "E1 class 1 gone": lambda: run(without("ni_class_1_employer")),
            "E2 and rise": lambda: run(without("ni_class_1_employer"), RISE),
            "E3 class 1 gone, half": lambda: run(without("ni_class_1_employer"), incidence=0.5),
            "E4 price gone, late, 0": lambda: late(0),
            "E5 price gone, start, 0": lambda: run(without(CAR)),
            "E6 price gone, late, half": lambda: late(0.5),
            "E7 price gone, start, half": lambda: run(without(CAR), incidence=0.5),
            "E8 tenth, 0": lambda: run(TENTH),
            "E9 tenth, half": lambda: run(TENTH, incidence=0.5),
            "E10 total gone, half": lambda: run(without("ni_employer"), incidence=0.5),
            "E11 micro, class 1 gone, half": lambda: run(without("ni_class_1_employer"), incidence=0.5, cls=Microsimulation),
            "E12 pension 3%, rise, 0": lambda: run(PENSION, RISE),
            "E13 pension 3%, rise, half": lambda: run(PENSION, RISE, incidence=0.5),
        }
    )
