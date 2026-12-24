import signal
import warnings

import numpy as np
import pandas as pd
import pytest

from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_uk import Scenario, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset, filter_dataset

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
LINES = []


def look(name, f):
    def late(*args):
        raise TimeoutError("took 100 s")

    signal.signal(signal.SIGALRM, late)
    signal.alarm(100)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = f()
    except BaseException as error:
        out = f"RAISED {type(error).__name__}: {str(error)[:230]}"
    finally:
        signal.alarm(0)
    LINES.append(f"{name} => {out}")


def v(sim, name, year=2026, every=False):
    a = np.asarray(sim.calculate(name, year))
    a = a.astype(float) if a.dtype.kind in "biuf" else a
    return [round(float(x), 2) for x in a] if every else round(float(a[0]), 2)


def show():
    pytest.fail("\n".join(LINES), pytrace=False)


from policyengine_core.entities import build_entity
from policyengine_core.parameters import ParameterNode
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_core.variables import Variable
from policyengine_core.periods import YEAR
from policyengine_uk.utils.aggregate_impact.guard import _restore, _set_guard_value, snapshot_inputs
from policyengine_uk.utils.dependencies import calculate_dependency_contributions
from policyengine_uk.utils.supplied_inputs import set_model_value

PERSON = build_entity("person", "people", "Person", is_person=True)


def var(name, formula=None, default=0):
    body = dict(value_type=float, entity=PERSON, definition_period=YEAR, label=name, default_value=default)
    if formula:
        body["formula"] = formula
    return type(name, (Variable,), body)


leaf = var("leaf", lambda person, period: 10.0)
given = var("given", default=10)


def f_set(person, period):
    b = person.simulation.get_branch("b")
    b.set_input("given", period, [15.0])
    return b.calculate("given", period) + person("leaf", period)


def f_neutral(person, period):
    b = person.simulation.get_branch("b", clone_system=True)
    b.tax_benefit_system.neutralize_variable("given")
    return b.calculate("given", period) + person("leaf", period)


def f_own(person, period):
    amount = person("leaf", period)
    person.simulation.set_input("given", period, 2 * amount)
    return person("given", period) + amount


def f_twice(person, period):
    b = person.simulation.get_branch("b")
    b.set_input("given", period, [1.0])
    first = b.calculate("given", period)
    b.set_input("given", period, [2.0])
    return first + b.calculate("given", period) + person("leaf", period)


def f_sum(person, period):
    return person("given", period) + person("leaf", period)


def small(formula, value=13.0):
    system = TaxBenefitSystem([PERSON])
    system.parameters = ParameterNode("", data={})
    for x in (leaf, given, var("target", formula)):
        system.add_variable(x)
    s = CoreSimulation(tax_benefit_system=system, situation={"people": {"p": {}}}, trace=True)
    s.set_input("given", 2026, [value])
    return s


def test_probe():
    for name, f in (("set", f_set), ("neutral", f_neutral), ("own", f_own), ("twice", f_twice), ("sum", f_sum)):
        look(f"small {name}", lambda: (lambda s: (s.calculate("target", 2026).tolist(), calculate_dependency_contributions(s, "target", 2026).to_dict()))(small(f)))
    look("small sum, negative", lambda: calculate_dependency_contributions(small(f_sum, -5.0), "target", 2026).to_dict())

    def uk(people, year=2026, **sim):
        return Simulation(situation={"people": people}, trace=True, **sim)
    single = {"a": {"age": {2026: 40}, "employment_income": {2026: 30000}}}
    couple = {"a": {"age": {2026: 40}, "employment_income": {2026: 60000}, "capital_gains": {2026: 20000}, "property_income": {2026: 900}},
              "b": {"age": {2026: 38}, "employment_income": {2026: 5000}, "is_disabled_for_benefits": {2026: True}},
              "c": {"age": {2026: 3}}}
    old = {"a": {"age": {2026: 70}, "employment_income": {2026: 20000}, "savings": {2026: 15000}, "state_pension_reported": {2026: 6000}},
           "b": {"age": {2026: 71}}}

    def guard():
        s = uk({"a": {"age": {2026: 60}}, "b": {"age": {2026: 60}}})
        set_model_value(s, "private_pension_income", period(2026), [1000.0, 2000.0])
        original = s.tax_benefit_system.get_variable("private_pension_income").__class__

        class N(Reform):
            def apply(self):
                self.neutralize_variable("private_pension_income")

        class B(Reform):
            def apply(self):
                self.replace_variable(original)
        s.apply_reform(N)
        control = s.clone()
        shot = snapshot_inputs(s, ["private_pension_income"])
        _set_guard_value(s, "private_pension_income", period(2026), [1100.0, 2100.0])
        _restore(s, "private_pension_income", shot)
        out = []
        for x in (control, s):
            x.apply_reform(B)
            out.append((v(x, "private_pension_income", 2026, True), sorted(str(k) for k in x._model_values if k[0] == "private_pension_income")))
        return out
    look("guard: control, treated", guard)
    names = ["marginal_tax_rate", "marginal_tax_rate_wrt_employer_cost", "marginal_tax_rate_on_capital_gains", "esa_income_eligible",
             "pension_credit_assessable_capital", "pension_credit_earnings_income_tax", "tax_credits_applicable_income",
             "uc_non_dep_receives_pension_credit", "makes_marriage_allowance_election", "uses_property_allowance",
             "employment_income_behavioral_response", "relative_income_change", "relative_wage_change", "capital_gains_behavioural_response",
             "income_tax", "household_net_income", "universal_credit", "pension_credit", "uc_LCWRA_element"]
    for who, people in (("single", single), ("couple", couple), ("old", old)):
        for name in names:
            def one():
                s = uk(people)
                c = calculate_dependency_contributions(s, name, 2026)
                return f"{len(c)} contributions, sum {round(float(c.sum()), 2)}, value {round(float(np.asarray(s.calculate(name, 2026), dtype=float).mean()), 2)}"
            look(f"{who} {name}", one)
    show()
