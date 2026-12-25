"""Throwaway check."""
import importlib.util
import multiprocessing
import time

import numpy as np
import pytest
from policyengine_core.periods import period as as_period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    income_tax_with_inputs_zeroed,
    person_variable_with_inputs,
    person_variable_with_inputs_zeroed,
)

TAX = "income_tax_before_winter_fuel_payment_charge"
TAX_YEAR = 2026
ELECTION = "makes_marriage_allowance_election"
RELINQUISHED = "marriage_allowance_relinquished"
CHOICES = ([False, False], [True, False], [False, True])


def couple(people_inputs, reform):
    people = {
        f"s{i}": {k: {TAX_YEAR: v} for k, v in d.items()}
        for i, d in enumerate(people_inputs)
    }
    names = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"couple": {"members": names, "is_married": {TAX_YEAR: True}}},
            "households": {"home": {"members": names, "region": {TAX_YEAR: "LONDON"}}},
        },
        reform=reform,
    )


def reform_of(rule):
    class income_tax_charges(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR

        def formula(person, period, parameters):
            return rule(person, period)

    class R(Reform):
        def apply(self):
            self.update_variable(income_tax_charges)

    return R


def partner(person, x):
    return person.benunit.sum(x) - x


def zeroed(person, period, output, names=("employment_income",)):
    return person_variable_with_inputs_zeroed(
        person.simulation, period, list(names), output
    )


def p1(how, rate=2):
    def rule(person, period):
        earned = person("employment_income", period) > 0
        if not earned.any():
            return np.zeros(person.count)
        if how == "variable":
            tax = zeroed(person, period, TAX)
        elif how == "helper":
            tax = income_tax_with_inputs_zeroed(
                person.simulation, period, ["employment_income"]
            )
        else:
            tax = person("pension_credit_income_tax_without_employment_income", period)
        return rate * earned * (person(RELINQUISHED, period) > 0) * partner(person, tax)

    return rule


def pa(person, period):
    pa = zeroed(person, period, "personal_allowance")
    up = person(RELINQUISHED, period) > 0
    return 0.3 * np.maximum(0, 12_570 - pa) + 0.05 * up * pa / 100


def received(person, period):
    r = zeroed(person, period, "marriage_allowance")
    return 0.35 * r - 0.1 * partner(person, r)


def steps(names, rate):
    def rule(person, period):
        total = np.zeros(person.count)
        up = person(RELINQUISHED, period) > 0
        for name in names:
            if (person(name, period) > 0).any():
                total += rate * up * partner(person, zeroed(person, period, TAX, (name,)))
        return total

    return rule


def halved(person, period):
    e = person("employment_income", period)
    pa = person_variable_with_inputs(
        person.simulation, period, {"employment_income": e / 2}, "personal_allowance"
    )
    return 0.1 * np.maximum(0, 12_570 - pa)


def halvedup(person, period):
    up = person(RELINQUISHED, period) > 0
    e = person("employment_income", period)
    given = person_variable_with_inputs(
        person.simulation, period, {"employment_income": e / 2}, RELINQUISHED
    )
    return 0.1 * given * up


def gap(person, period):
    up = person(RELINQUISHED, period) > 0
    if not up.any():
        return np.zeros(person.count)
    net = zeroed(person, period, "net_income")
    return 0.15 * np.maximum(0, person("property_rental_income", period) - net) * up


LIMIT = 330
MAIN = importlib.util.find_spec("policyengine_uk.utils.compared_choices") is None
TWO = ("employment_income", "private_pension_income")
RULES = {
    "p1variable": p1("variable"),
    "pa": pa,
    "received": received,
    "two": steps(TWO, 0.5),
    "tworelief": steps(TWO, -0.3),
    "three": steps((*TWO, "savings_interest_income"), 0.6),
    "halved": halved,
    "halvedup": halvedup,
    "gap": gap,
}
P1 = [
    dict(age=60, employment_income=100.0, private_pension_income=11_900.0),
    dict(age=60, employment_income=17_000.0, private_pension_income=13_000.0),
]


def draw(rng):
    def one():
        d = dict(
            age=int(rng.choice([40, 60, 72])),
            savings_interest_income=float(rng.choice([0, 0, 3_000])),
            employment_income=float(
                rng.choice([0, 100, 5_000, 9_000, 10_900, 12_000, 17_000, 30_000])
            ),
            private_pension_income=float(rng.choice([0, 0, 1_000, 6_000, 11_900, 13_000])),
        )
        if rng.random() < 0.3:
            d.update(
                property_income=1_700.0,
                property_rental_income=2_000.0,
                property_finance_costs=100.0,
            )
        return d

    return [one(), one()]


def draw_close(rng):
    """Couples near the allowance, half of them landlords with finance costs."""

    def one(pay, pension):
        d = dict(
            age=int(rng.choice([40, 60, 72])),
            employment_income=float(rng.choice(pay)),
            private_pension_income=float(rng.choice(pension)),
            savings_interest_income=float(rng.choice([0, 0, 0, 3_000])),
        )
        if rng.random() < 0.5:
            rent = float(rng.choice([800, 2_000, 2_000, 5_000]))
            d.update(
                property_income=rent - 300,
                property_rental_income=rent,
                property_finance_costs=float(rng.choice([50, 100, 600])),
            )
        return d

    pair = [
        one([0, 100, 3_000, 9_000, 10_900, 11_800], [0, 0, 1_000, 9_000, 11_900]),
        one([0, 5_000, 12_000, 17_000, 30_000], [0, 9_000, 13_000]),
    ]
    return pair[:: int(rng.choice([1, -1]))]


def couples():
    rng = np.random.default_rng(5)
    old = [draw(rng) for _ in range(19)]
    rng = np.random.default_rng(13)
    return [P1, old[0], old[3], old[8]] + [draw_close(rng) for _ in range(21)]


def made(people, reform, choice):
    """The simulation once the model has made this choice."""
    s = couple(people, reform)
    s.get_holder(ELECTION).put_in_cache(
        np.array(choice), as_period(TAX_YEAR), s.branch_name, derived=True
    )
    return s


def household(name, k, path):
    """One couple, in a process of its own."""
    reform = reform_of(RULES[name])
    people = couples()[k]

    def say(text):
        with open(path, "a") as f:
            f.write(text)

    try:
        t = time.time()
        auto = couple(people, reform)
        elected = tuple(auto.calculate(ELECTION, TAX_YEAR).tolist())
        total = float(auto.calculate(TAX, TAX_YEAR).sum())
        code = {(False, False): "n", (True, False): "a", (False, True): "b"}[elected]
        say(f"{k}{code}{total:.0f}({time.time() - t:.0f}s)")
        if MAIN:
            return
        totals = {
            tuple(c): float(made(people, reform, c).calculate(TAX, TAX_YEAR).sum())
            for c in CHOICES
        }
        if total > min(totals.values()) + 0.02 or abs(total - totals[elected]) > 0.02:
            say("BAD" + "/".join(f"{v:.0f}" for v in totals.values()))
    except BaseException as e:
        say(f"!{type(e).__name__}")


@pytest.mark.parametrize("name", RULES)
def test_drawn(name, tmp_path):
    fork = multiprocessing.get_context("fork")
    path = tmp_path / "rows"
    path.write_text("")
    start = time.time()
    for k in range(25):
        left = LIMIT - (time.time() - start)
        if left < 5:
            break
        child = fork.Process(target=household, args=(name, k, str(path)))
        child.start()
        child.join(min(left, 60))
        if child.is_alive():
            child.kill()
            child.join()
            with open(path, "a") as f:
                f.write("~stopped")
        with open(path, "a") as f:
            f.write(" ")
    text = path.read_text()
    cut = [text[i : i + 330] for i in range(0, len(text), 330)]
    pytest.fail("\n".join(f"E   {name}: {x}" for x in cut), pytrace=False)
