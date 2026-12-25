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


CASES = {
    "tenth 2015": (2015, [ONE], TENTH),
    "tenth 2016": (2016, [ONE], TENTH),
    "tenth 2015 couple+child": (2015, [ONE, {"age": 35, PAY: 9_000}, {"age": 5}], TENTH),
    "last 2017": (2017, [ONE], LAST),
    "last direct": (2030, [{**ONE, PAY: {2029: 30_000, 2030: 40_000}}], LAST),
    "last, 2029 first": (
        2030, [{**ONE, PAY: {2029: 30_000, 2030: 40_000}}], LAST,
        [("employment_income", 2029), ("household_net_income", 2029)],
    ),
    "last, 2028 too, 2029 first": (
        2030, [{**ONE, PAY: {2028: 20_000, 2029: 30_000, 2030: 40_000}}], LAST,
        [("household_net_income", 2028), ("household_net_income", 2029)],
    ),
    "last, 2028 too, direct": (
        2030, [{**ONE, PAY: {2028: 20_000, 2029: 30_000, 2030: 40_000}}], LAST,
    ),
    "tenth lsr": (2030, [ONE], (TENTH, LSR)),
    "tenth rise lsr": (2030, [{**ONE, **CAR}], (TENTH, RISE, LSR)),
    "no c1 lsr": (2030, [{**ONE, **CAR}], (without("ni_class_1_employer"), LSR)),
    "rise lsr": (2030, [{**ONE, **CAR}], {**RISE, **LSR}),
    "rate lsr": (2030, [ONE], {**RATE, **LSR}),
    "pension lsr rise": (
        2030, [{**ONE, **CAR}],
        (defining("employer_pension_contributions", lambda p, t: pay_of(p, t) * 0.03), RISE, LSR),
    ),
    "equal c1, rate, lsr": (
        2030, [ONE],
        (
            defining(
                "ni_class_1_employer",
                lambda p, t: 0.16 * np.maximum(p("ni_class_1_income", t) - 5_000, 0),
            ),
            RATE, LSR,
        ),
    ),
    "equal c1, rate": (
        2030, [ONE],
        (
            defining(
                "ni_class_1_employer",
                lambda p, t: 0.16 * np.maximum(p("ni_class_1_income", t) - 5_000, 0),
            ),
            RATE,
        ),
    ),
    "c1 on benefits": (
        2030, [{**ONE, **CAR}, {"age": 30, PAY: 20_000}],
        defining(
            "ni_class_1_income", lambda p, t: pay_of(p, t) + p("benefits_in_kind", t)
        ),
    ),
    "benefit from net income": (
        2030, [ONE, {"age": 30, PAY: 20_000}],
        defining(
            "benefits_in_kind",
            lambda p, t: p.household("household_net_income", t) * 0.1,
        ),
    ),
    "benefit from tax": (
        2030, [ONE, {"age": 30, PAY: 20_000}],
        defining("benefits_in_kind", lambda p, t: p("income_tax", t) * 0.5),
    ),
    "benefit from employer cost": (
        2030, [ONE], defining("benefits_in_kind", lambda p, t: p("employer_cost", t) * 0.1),
    ),
    "benefit from employer ni": (
        2030, [ONE],
        defining("benefits_in_kind", lambda p, t: p("ni_class_1_employer", t) * 0.5),
    ),
    "benefit from baseline cost": (
        2030, [ONE],
        defining("benefits_in_kind", lambda p, t: p("baseline_employer_cost", t) * 0.1),
    ),
    "benefit from hours": (
        2030, [{**ONE, "weekly_hours": 35}],
        defining("benefits_in_kind", lambda p, t: p("weekly_hours", t) * 100),
    ),
    "over 18 liable": (
        2030, [{"age": 17, PAY: 60_000}, {**ONE, **CAR}],
        defining("over_16", lambda p, t: p("age", t) >= 18, bool),
    ),
    "price from pay": (
        2030, [{**ONE, "company_car_co2_emissions": 0, "company_car_fuel_type": "ELECTRIC"}],
        defining("company_car_list_price", lambda p, t: pay_of(p, t)),
    ),
    "smp from pay last year": (
        2030, [{**ONE, **CAR, PAY: {2029: 30_000, 2030: 40_000}}],
        (defining("statutory_maternity_pay", lambda p, t: pay_of(p, t.last_year) * 0.1), RISE),
    ),
    "pension from pay two years back": (
        2030, [{**ONE, **CAR, PAY: {2028: 30_000, 2030: 40_000}}],
        (defining("employer_pension_contributions", lambda p, t: pay_of(p, t.last_year.last_year) * 0.1), RISE),
    ),
    "benefit two years back": (
        2030, [{**ONE, PAY: {2028: 30_000, 2030: 40_000}}],
        defining("benefits_in_kind", lambda p, t: pay_of(p, t.last_year.last_year) * 0.1),
    ),
    "benefit next year": (
        2029, [{**ONE, PAY: {2029: 30_000}}],
        defining("benefits_in_kind", lambda p, t: pay_of(p, t.offset(1)) * 0.1),
    ),
    "bonus in employment_income adds": (
        2030, [{**ONE, **CAR}],
        (defining("statutory_sick_pay", lambda p, t: p("age", t) * 10), RISE),
    ),
    "excess from pay": (
        2030, [ONE],
        defining("salary_sacrifice_pension_ni_excess", lambda p, t: pay_of(p, t) * 0.1),
    ),
    "haircut from pay before lsr": (
        2030, [{**ONE, **CAR}],
        (defining("salary_sacrifice_broad_base_haircut", lambda p, t: -p(PAY, t) * 0.01), RISE),
    ),
}


@pytest.mark.parametrize("part", [0, 1, 2])
def test_formulas(part):
    lines = [show(n, *c) for n, c in list(CASES.items())[part::3]]
    pytest.fail("\n".join(lines), pytrace=False)


def test_marginal_and_years():
    lines = []
    names = [CHANGE, "marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "gov_balance", "household_net_income", "benefits_in_kind"]
    for n, reform in {"tenth": TENTH, "rise": RISE, "no c1": without("ni_class_1_employer"), "pension": defining("employer_pension_contributions", lambda p, t: pay_of(p, t) * 0.03)}.items():
        lines.append(show(f"mtr {n}", 2030, [{**ONE, **CAR}, {"age": 30, PAY: 20_000}], reform, names=names))
    for order in ([2026, 2027, 2028], [2028, 2027, 2026]):
        sim = Simulation(situation=home(2026, ONE), reform=TENTH)
        got = {y: sim.calculate(CHANGE, y).item() for y in order}
        got.update({f"net{y}": sim.calculate("household_net_income", y).item() for y in order})
        lines.append(f"years {order}: " + str({k: round(x, 2) for k, x in sorted(got.items(), key=str)}))
    # A static run: the response variable itself taken away.
    lines.append(show("static", 2030, [{**ONE, **CAR}], (without(CHANGE), RISE)))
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


@pytest.mark.parametrize("case", ["late", "sample", "clone", "channels"])
def test_datasets(case):
    lines = []

    def a(sim, n):
        return np.asarray(sim.calculate(n, 2030), dtype=float)

    price, whole = data()
    names = [CHANGE, "baseline_employer_cost", "adjusted_employer_cost", "employer_cost", "household_net_income", "income_tax", "employer_ni_response_consumer_incidence", "employer_ni_response_capital_incidence"]
    for label, reform in {"rise": {**RISE, **RATE}, "half": {**RISE, **HALF}, "tenth half": (TENTH, HALF), "no c1 half": (without("ni_class_1_employer"), HALF)}.items():
        try:
            full = Simulation(dataset=whole, reform=reform)
            if case == "late":
                other = Simulation(dataset=data(True)[1], reform=reform)
                a(other, "household_net_income")
                other.set_input("company_car_list_price", 2030, price)
                gap = {n: np.abs(a(other, n) - a(full, n)).max() for n in names}
            elif case == "clone":
                a(full, "household_net_income")
                other = full.clone()
                branch = full.get_branch("mine")
                branch.set_input("company_car_list_price", 2030, 0 * price)
                fresh = Simulation(dataset=data(True)[1], reform=reform)
                gap = {n: max(np.abs(a(other, n) - a(full, n)).max(), np.abs(a(branch, n) - a(fresh, n)).max()) for n in names}
            elif case == "sample":
                other = Simulation(dataset=whole, reform=reform)
                other.subsample(6, seed=1)
                ids = np.asarray(other.calculate("person_id", 2030)).astype(int)
                gap = {n: np.abs(a(other, n) - a(full, n)[ids - 1]).max() for n in names[:4]}
                gap["n"] = len(ids)
            else:
                w = a(full, "person_weight")
                rebuilt = (w * (a(full, "adjusted_employer_cost") - a(full, "baseline_employer_cost"))).sum()
                actual = (w * (a(full, "employer_cost") - a(full.baseline, "employer_cost"))).sum()
                gap = {"rebuilt": rebuilt, "actual": actual, "consumer": (w * a(full, names[-2])).sum(), "capital": (w * a(full, names[-1])).sum(), "change": (w * a(full, CHANGE)).sum()}
            lines.append(f"{case} {label}: " + " ".join(f"{k[:22]}={x:.3f}" for k, x in gap.items()))
        except Exception as e:
            lines.append(f"{case} {label}: {type(e).__name__} {str(e)[:120]}")
    pytest.fail("\n".join(lines), pytrace=False)
