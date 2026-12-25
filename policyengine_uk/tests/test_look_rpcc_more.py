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


CASES = {
    "tenth 2015": (2015, [ONE], TENTH),
    "tenth 2016": (2016, [ONE], TENTH),
    "last 2016": (2016, [ONE], LAST),
    "tenth car": (2030, [DRIVER], TENTH, [], [CHANGE, "marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "gov_balance"]),
    "2014 rate": (2014, [DRIVER], RATE),
    "2014 rate from 2010": (2014, [DRIVER], {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2010-01-01.2100-12-31": 0.16}}),
    "2036 rate+rise": (2036, [DRIVER], {**RISE, **RATE}),
    "2060 rate+rise": (2060, [DRIVER], {**RISE, **RATE}),
    "2022 1a rate": (2022, [DRIVER], {C1 + "rate": {SPAN: 0.2}}),
    "2022 1a off": (2022, [DRIVER], {C1 + "in_effect": {SPAN: False}}),
    "2026 1a on": (2026, [DRIVER], {C1 + "in_effect": {SPAN: True}}),
    "c1 from pay two years back": (2030, [HIST], share("ni_class_1_employer", lambda p, t: pay_of(p, t.last_year.last_year) * 0.1)),
    "c1 from last year": (2030, [HIST], share("ni_class_1_employer", lambda p, t: pay_of(p, t.last_year) * 0.1)),
    "liable by last year": (2030, [HIST], defining("ni_class_1_secondary_liable", lambda p, t: pay_of(p, t.last_year) > 35_000, bool)),
    "liable by two years back": (2030, [HIST], defining("ni_class_1_secondary_liable", lambda p, t: pay_of(p, t.last_year.last_year) > 35_000, bool)),
    "smp two years back, rise": (2030, [HIST], (share("statutory_maternity_pay", lambda p, t: pay_of(p, t.last_year.last_year) * 0.1), RISE)),
    "pension from class 1, rise": (2030, [DRIVER], (share("employer_pension_contributions", lambda p, t: p("ni_class_1_employer", t) * 0.5), RISE)),
    "pension from employer cost last year, rise": (2030, [HIST], (share("employer_pension_contributions", lambda p, t: p("ni_class_1_income", t.last_year) * 0.03), RISE)),
    "benefit from adjusted cost": (2030, [ONE], share("benefits_in_kind", lambda p, t: p("adjusted_employer_cost", t) * 0.1)),
    "benefit from employer cost": (2030, [ONE], share("benefits_in_kind", lambda p, t: p("employer_cost", t) * 0.1)),
    "apprentice by net income": (2030, [{"age": 23, PAY: 40_000}], defining("is_apprentice", lambda p, t: p.household("household_net_income", t) < 90_000, bool)),
    "car price by class 1a last year": (2030, [HIST], share("company_car_list_price", lambda p, t: p("ni_employer", t) * 5)),
    "excess from pay, rise": (2030, [DRIVER], (share("salary_sacrifice_pension_ni_excess", lambda p, t: pay_of(p, t) * 0.1), RISE)),
    "excess from pay, rate": (2030, [DRIVER], (share("salary_sacrifice_pension_ni_excess", lambda p, t: pay_of(p, t) * 0.1), RATE)),
    "returned from pay before, rise": (2030, [DRIVER], (share("salary_sacrifice_returned_to_income", lambda p, t: p(PAY, t) * 0.1), RISE)),
    "wage floor": (2030, [DRIVER], share(PAY, lambda p, t: p("age", t) * 1_000)),
    "smp from net income, rise": (2030, [DRIVER], (share("statutory_maternity_pay", lambda p, t: p("age", t) * 0 + p("income_tax", t) * 0), RISE)),
    "c1 45% above 30k": (2030, [DRIVER], share("ni_class_1_employer", lambda p, t: 0.45 * np.maximum(p("ni_class_1_income", t) - 30_000, 0))),
    "c1 cap 4000": (2030, [DRIVER], (share("ni_class_1_employer", lambda p, t: np.minimum(0.15 * np.maximum(p("ni_class_1_income", t) - 5_000, 0), 4_000)), RISE)),
    "partner's pay gives the benefit": (2030, [ONE, {"age": 30, PAY: 20_000}], share("benefits_in_kind", lambda p, t: p.household.sum(p.household.members("employment_income", t)) * 0.1 if False else p.household.project(p.household.sum(p.household.members("employment_income", t))) * 0.1)),
}


@pytest.mark.parametrize("part", [0, 1, 2])
def test_formulas(part):
    lines = [show(n, *c) for n, c in list(CASES.items())[part::3]]
    pytest.fail("\n".join(lines), pytrace=False)


def values(sim, year=2030):
    return "|".join(",".join(f"{float(x):.2f}" for x in sim.calculate(n, year)) for n in OUT)


def attempt(name, f):
    try:
        return f"{name}: {f()}"
    except Exception as e:
        return f"{name}: {type(e).__name__} {str(e)[:120]}"


def test_other_routes():
    two = [DRIVER, {"age": 20, PAY: 60_000}]
    lines = []

    def assigned():
        sim = Simulation(situation=home(2030, *two), reform={**RISE, **RATE})
        sim.baseline = Simulation(situation=home(2030, *two), reform=RATE)
        return values(sim)

    def assigned_late():
        start = [{**DRIVER, "company_car_list_price": 0}, two[1]]
        sim = Simulation(situation=home(2030, *start), reform={**RISE, **RATE})
        sim.baseline = Simulation(situation=home(2030, *start), reform=RATE)
        values(sim)
        sim.set_input("company_car_list_price", 2030, [50_000, 0])
        return values(sim)

    def swapped():
        sim = Simulation(situation=home(2030, *two), reform={**RISE, **RATE})
        values(sim)
        sim.build_from_situation(home(2030, *two[::-1]))
        return values(sim)

    def axes(reform):
        s = home(2030, DRIVER)
        s["axes"] = [[{"name": PAY, "min": 0, "max": 60_000, "count": 4, "period": 2030}]]
        return values(Simulation(situation=s, reform=reform))

    def growth():
        sim = Simulation(situation=home(2027, *two), reform={"gov.economic_assumptions.yoy_growth.obr.consumer_price_index": {"2028-01-01.2030-12-31": 0.2}})
        return ",".join(f"{x:.2f}" for x in sim.calculate(CHANGE, 2030))

    def carried():
        return values(Simulation(situation=home(2027, *two), reform=RISE))

    def late_two_years():
        s = {PAY: {2029: 40_000, 2030: 40_000}}
        sim = Simulation(situation=home(2029, {**DRIVER, "company_car_list_price": 0, **s}), reform={**RISE, **RATE})
        values(sim, 2029), values(sim, 2030)
        sim.set_input("company_car_list_price", 2029, [50_000])
        whole = Simulation(situation=home(2029, {**DRIVER, **s}), reform={**RISE, **RATE})
        return [values(sim, y) == values(whole, y) for y in (2030, 2029)]

    def pay_set_final():
        sim = Simulation(situation=home(2030, *two), reform=RISE)
        sim.set_input("employment_income", 2030, [40_000, 50_000])
        return values(sim)

    def negative():
        return values(Simulation(situation=home(2030, {**DRIVER, PAY: -500}, {**DRIVER, "company_car_list_price": -10}), reform={**RISE, **RATE}))

    def data_projected():
        price, d = data()
        d.time_period = "2026"
        sim = Simulation(dataset=d, reform={**RISE, **RATE})
        gap = np.asarray(sim.calculate("employer_cost", 2030)) - np.asarray(sim.calculate("baseline_employer_cost", 2030))
        pay = np.asarray(sim.calculate("employment_income", 2030))
        return f"max gap where paid {np.abs(gap[pay > 1]).max():.3f} n={(pay > 1).sum()}"

    for f in (assigned, assigned_late, swapped, growth, carried, late_two_years, pay_set_final, negative, data_projected):
        lines.append(attempt(f.__name__, f))
    lines.append(attempt("axes rise+rate", lambda: axes({**RISE, **RATE})))
    pytest.fail("\n".join(lines), pytrace=False)


def data(late=False):
    g = np.random.default_rng(5)
    n = 40
    home_of = np.repeat(np.arange(1, 21), 2)
    price = np.where(g.random(n) < 0.6, g.integers(10, 90, n) * 1_000, 0)
    pay = np.round(g.uniform(0, 110_000, n), 2)
    pay[::7] = 0
    return price, UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": np.arange(1, n + 1),
                "person_benunit_id": home_of,
                "person_household_id": home_of,
                "age": g.choice([15, 19, 23, 30, 45, 61, 70], n),
                "employment_income": pay,
                "company_car_list_price": 0 * price if late else price,
                "company_car_co2_emissions": 0 * price,
                "property_income": np.where(g.random(n) < 0.4, 1_500.0, 0.0),
                "self_employment_income": np.where(g.random(n) < 0.3, 4_000.0, 0.0),
            }
        ),
        benunit=pd.DataFrame({"benunit_id": np.arange(1, 21)}),
        household=pd.DataFrame(
            {
                "household_id": np.arange(1, 21),
                "household_weight": g.integers(1, 9, 20).astype(float) * 1_000,
                "region": g.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"], 20),
                "council_tax": [0] * 20,
                "tenure_type": ["OWNED_OUTRIGHT"] * 20,
                "rent": [0] * 20,
                "corporate_wealth": g.uniform(1, 90_000, 20),
                "food_and_non_alcoholic_beverages_consumption": g.uniform(1, 9_000, 20),
            }
        ),
        fiscal_year=2030,
    )


