"""Throwaway check."""

import itertools
import multiprocessing
import tempfile
import time

import numpy as np
import pytest
from policyengine_core.periods import period as as_period
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.model_api import YEAR, Person, Variable, where
from policyengine_uk.utils.measurement_branches import measurement_branch
from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_earnings_income_tax import (
    income_tax_with_inputs_zeroed,
    person_variable_with_inputs,
    person_variable_with_inputs_zeroed,
)

TAX = "income_tax_before_winter_fuel_payment_charge"
ELECTION = "makes_marriage_allowance_election"
UP = "marriage_allowance_relinquished"
ROUTE = "uses_property_allowance"
CHOICES = ([False, False], [True, False], [False, True])


def homes(couples, year=2026, region="LONDON", reform=None, extra=None, shared=False):
    people, units, places = {}, {}, {}
    for j, pair in enumerate(couples):
        names = [f"p{j}_{i}" for i in range(len(pair))]
        for n, d in zip(names, pair):
            people[n] = {k: {year: v} for k, v in d.items() if k != "single"}
        units[f"u{j}"] = {
            "members": names,
            "is_married": {year: not any("single" in d for d in pair)},
        }
        if shared and places:
            places["h0"]["members"] += names
        else:
            places[f"h{j}"] = {"members": list(names), "region": {year: region}}
    return Simulation(
        situation={"people": people, "benunits": units, "households": places},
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


def by_hand(person, period, inputs, output, drop):
    s = person.simulation
    name = "my_counterfactual"
    while name in s.branches or name in s._get_visible_branch_names():
        name += "_"
    b = s.get_branch(name)
    try:
        if drop:
            b.drop_computed_arrays()
        for k, v in inputs.items():
            b.set_input(k, period, v)
        return b.populations["person"](output, period)
    finally:
        del s.branches[name]


def measured(person, period, inputs, output, drop=None):
    b = measurement_branch(person.simulation, "my_measure", period, inputs)
    return b.populations["person"](output, period)


def way(how, person, period, inputs, output):
    if how == "variable":
        return person_variable_with_inputs(person.simulation, period, inputs, output)
    if how == "helper":
        assert output == TAX
        return income_tax_with_inputs_zeroed(person.simulation, period, list(inputs))
    if how == "set":
        return by_hand(person, period, inputs, output, False)
    if how == "drop":
        return by_hand(person, period, inputs, output, True)
    return measured(person, period, inputs, output)


def exact_report(person, period):
    earned = person("employment_income", period) > 0
    if not earned.any():
        return np.zeros(person.count)
    tax = person_variable_with_inputs_zeroed(
        person.simulation, period, ["employment_income"], TAX
    )
    return 2 * earned * (person(UP, period) > 0) * (person.benunit.sum(tax) - tax)


def without_pay(how, rate=2, own=False):
    def rule(person, period):
        earned = person("employment_income", period) > 0
        if not earned.any():
            return np.zeros(person.count)
        nil = {"employment_income": np.zeros(person.count)}
        tax = way(how, person, period, nil, TAX)
        who = tax if own else partner(person, tax)
        return rate * earned * (person(UP, period) > 0) * who

    return rule


def half(how, rate=0.1):
    def rule(person, period):
        pay = {"employment_income": person("employment_income", period) / 2}
        given = way(how, person, period, pay, UP)
        return rate * given * (person(UP, period) > 0)

    return rule


def gap(how, rate=0.15):
    def rule(person, period):
        up = person(UP, period) > 0
        if not up.any():
            return np.zeros(person.count)
        nil = {"employment_income": np.zeros(person.count)}
        net = way(how, person, period, nil, "net_income")
        rent = person("property_rental_income", period)
        return rate * up * np.maximum(0, rent - net)

    return rule


def on_route(person, period):
    up = person(UP, period) > 0
    used = person.benunit.any(person(ROUTE, period))
    return 300 * used * (partner(person, up) > 0)


def elector_260(person, period):
    return 260.0 * (person(UP, period) > 0)


def both_80_100(person, period):
    up = person(UP, period) > 0
    return 80.0 * up + 100.0 * (partner(person, up) > 0)


def partner_300(person, period):
    up = person(UP, period) > 0
    earns = person("employment_income", period) > 20_000
    return 300.0 * earns * (partner(person, up) > 0)


def moved(person, period):
    up = person(UP, period) > 0
    earns = person("employment_income", period) > 20_000
    return where(earns, 300 * (partner(person, up) > 0), 400 * ~up)


def pay(age, amount, **more):
    return dict(age=age, employment_income=float(amount), **more)


def let(rent, costs, finance):
    return dict(
        property_rental_income=float(rent),
        property_income=float(rent - costs),
        property_finance_costs=float(finance),
    )


P1 = [
    pay(60, 100, private_pension_income=11_900.0),
    pay(60, 17_000, private_pension_income=13_000.0),
]
P2 = [pay(40, 9_000, **let(2_000, 300, 0)), pay(38, 30_000)]
OLDER = [pay(70, 30_000), pay(70, 9_000)]
LANDLORD = [pay(40, 11_000, **let(2_000, 300, 100)), pay(38, 30_000)]
LOWER = [pay(40, 10_900, **let(2_000, 300, 100)), pay(38, 30_000)]
SMALL = [pay(40, 12_000, **let(800, 0, 50)), pay(38, 14_000)]
AT = [pay(40, 11_000, **let(1_000, 0, 400)), pay(38, 13_000)]
CREDIT = [pay(70, 30_000, other_tax_credits=3_486.0), pay(70, 9_000)]
PENSIONER_LETS = [
    pay(60, 1_000, private_pension_income=11_000.0, **let(2_000, 300, 100)),
    pay(60, 17_000, private_pension_income=13_000.0),
]
OTHER_LETS = [
    pay(60, 100, private_pension_income=11_900.0),
    pay(60, 17_000, private_pension_income=13_000.0, **let(2_000, 300, 150)),
]
OTHER_LETS_MORE = [
    pay(60, 9_000, private_pension_income=3_000.0),
    pay(60, 5_000, private_pension_income=12_000.0, **let(5_000, 900, 600)),
]
SINGLE = [pay(40, 11_000, single=1, **let(2_000, 300, 100)), pay(38, 30_000)]
SCOTS = [pay(50, 6_000, private_pension_income=6_500.0), pay(50, 20_000)]


def show(s, year=2026):
    e = "".join("ny"[int(x)] for x in s.calculate(ELECTION, year))
    r = "".join("ny"[int(x)] for x in s.calculate(ROUTE, year))
    t = s.calculate("income_tax", year)
    return f"{e}/{r} {'+'.join(f'{x:.2f}' for x in t)}={t.sum():.2f}"


def supplied(rule, pair, **k):
    out = ["auto " + show(homes([pair], reform=reform_of(rule), **k), k.get("year", 2026))]
    for c in CHOICES:
        people = [{**d, ELECTION: bool(x)} for d, x in zip(pair, c)]
        s = homes([people], reform=reform_of(rule), **k)
        out.append(show(s, k.get("year", 2026)))
    return " | ".join(out)


def made(rule, pair, say, routes=True, year=2026, **k):
    """The model's choice, and the couple's tax on each choice stored as the
    model's own."""
    reform = reform_of(rule)
    s = homes([pair], reform=reform, year=year, **k)
    say("auto " + show(s, year))
    chosen = float(s.calculate(TAX, year).sum())
    totals = {}
    lets = [d.get("property_finance_costs", 0) > 0 for d in pair]
    ways = [None]
    if routes and any(lets):
        ways = [np.array(lets) & w for w in (True, False)]
    for route, c in itertools.product(ways, CHOICES):
        s = homes([pair], reform=reform, year=year, **k)
        if route is not None:
            s.get_holder(ROUTE).put_in_cache(
                route, as_period(year), s.branch_name, derived=True
            )
        s.get_holder(ELECTION).put_in_cache(
            np.array(c), as_period(year), s.branch_name, derived=True
        )
        t = float(s.calculate(TAX, year).sum())
        key = ("" if route is None else "UE"[int(not route.any())]) + "".join(
            "ny"[int(x)] for x in c
        )
        totals[key] = t
        say(f" {key}:{t:.0f}")
    best = min(totals.values())
    say(" LEAST" if chosen <= best + 0.02 else f" WORSE BY {chosen - best:.2f}")


def blacklist(rule, pair, say):
    s = homes([pair], reform=rule and reform_of(rule))
    say("kept " + show(s))
    for names in ([ELECTION], [UP, "marriage_allowance_if_income_conditions_met"], [ROUTE],
                  [ELECTION, UP, ROUTE, "marriage_allowance_if_income_conditions_met"]):
        s = homes([pair], reform=rule and reform_of(rule))
        s.opt_out_cache = True
        s.tax_benefit_system.cache_blacklist = set(names)
        try:
            say(f" | {len(names)}{names[0][:5]} " + show(s))
        except BaseException as e:
            say(f" | {len(names)}{names[0][:5]} {type(e).__name__}")
        finally:
            s.tax_benefit_system.cache_blacklist = None


def pooled(rule, say, shared=False):
    pairs = [P1, OLDER, LANDLORD, SINGLE, LOWER, SMALL, AT, PENSIONER_LETS, SCOTS]
    if shared:
        pairs = [P1, LOWER, OLDER]
    s = homes(pairs, reform=reform_of(rule), shared=shared)
    together = np.asarray(s.calculate(TAX, 2026)).reshape(-1, 2)
    e = np.asarray(s.calculate(ELECTION, 2026)).reshape(-1, 2)
    for j, pair in enumerate(pairs):
        a = homes([pair], reform=reform_of(rule))
        t = np.asarray(a.calculate(TAX, 2026))
        same = np.array_equal(t, together[j]) and np.array_equal(
            a.calculate(ELECTION, 2026), e[j]
        )
        say(f" {j}:{'same' if same else f'DIFFERS {t} {together[j]} {e[j]}'}")


HIGH = [pay(50, 50_000, private_pension_income=14_000.0, **let(5_000, 0, 1_900))]


def everyones(how, rate=1):
    def rule(person, period):
        earned = person("employment_income", period) > 0
        if not earned.any():
            return np.zeros(person.count)
        nil = {"employment_income": np.zeros(person.count)}
        return rate * earned * way(how, person, period, nil, TAX)

    return rule


def routes(rule, pair, say, **k):
    s = homes([pair], reform=reform_of(rule), **k)
    say("auto " + show(s))
    for used in (True, False):
        s = homes([pair], reform=reform_of(rule), **k)
        s.get_holder(ROUTE).put_in_cache(
            np.array([used] * len(pair)), as_period(2026), s.branch_name, derived=True
        )
        say(f" {'UE'[not used]}:{float(s.calculate(TAX, 2026).sum()):.0f}")


def without_input(name, rate, value=0.0):
    """A share of the tax the couple would pay with one input changed."""

    def rule(person, period):
        now = person(name, period)
        if not (now != value).any():
            return np.zeros(person.count)
        tax = person_variable_with_inputs(
            person.simulation, period, {name: np.full(person.count, value)}, TAX
        )
        return rate * (person(UP, period) > 0) * person.benunit.sum(tax)

    return rule


def unmarried(person, period):
    if not person.benunit("is_married", period).any():
        return np.zeros(person.count)
    tax = person_variable_with_inputs(
        person.simulation,
        period,
        {"is_married": np.zeros(person.benunit.count, dtype=bool)},
        TAX,
    )
    return 0.07 * (person(UP, period) > 0) * person.benunit.sum(tax)


BOTH_LET = [
    pay(40, 11_000, **let(2_000, 300, 100)),
    pay(38, 30_000, **let(3_000, 700, 900)),
]
CHARGED = [
    pay(82, 11_000, **let(2_000, 300, 100)),
    pay(80, 30_000, private_pension_income=9_000.0),
]
GIVES = [pay(60, 12_100, gift_aid=0.0), pay(60, 30_000, gift_aid=800.0)]
ELECTOR_GIVES = [pay(60, 12_900, gift_aid=800.0), pay(60, 30_000)]
WITHIN = [pay(60, 9_000), pay(60, 14_000)]


def limits(rule, say):
    for a, b in [
        (11_310, 12_570),
        (11_310, 12_571),
        (12_570, 12_570),
        (11_310, 13_830),
        (12_569.99, 13_829.99),
        (12_570, 13_830),
        (11_310, 50_270),
        (11_310, 50_271),
        (0, 0),
        (0, 20_000),
        (-5, 20_000),
    ]:
        s = homes([[pay(50, a), pay(49, b)]], reform=rule and reform_of(rule))
        say(f" {a}/{b}:{show(s)}")


def partial(say):
    for label, values in [
        ("first F only", [{ELECTION: False}, {}]),
        ("first T only", [{ELECTION: True}, {}]),
        ("up0 first", [{UP: 0.0}, {}]),
        ("up1260 first", [{UP: 1_260.0}, {}]),
        ("route F only", [{ROUTE: False}, {}]),
    ]:
        pair = [{**d, **v} for d, v in zip(LOWER, values)]
        say(f" {label}:" + show(homes([pair], reform=reform_of(gap("variable")))))


def orders(rule, pair, say):
    seen = {}
    for first in (
        "income_tax",
        ROUTE,
        ELECTION,
        "household_net_income",
        "pension_credit",
        "net_income",
        "winter_fuel_payment_charge",
    ):
        s = homes([pair], reform=rule and reform_of(rule))
        s.calculate(first, 2026)
        seen.setdefault(show(s), []).append(first)
    say(" ; ".join(f"{k} <- {len(v)}" for k, v in seen.items()))


def years(rule, pair, say):
    people = {}
    for i, d in enumerate(pair):
        people[f"p{i}"] = {
            k: {2026: v, 2027: v if k == "age" else v + 1_300 * (i == 0)}
            for k, v in d.items()
        }
    names = list(people)

    def make():
        return Simulation(
            situation={
                "people": people,
                "benunits": {"u": {"members": names, "is_married": {2026: True, 2027: True}}},
                "households": {"h": {"members": names, "region": {2026: "WALES", 2027: "WALES"}}},
            },
            reform=reform_of(rule),
        )

    s = make()
    say(f"26 {show(s)} 27 {show(s, 2027)}")
    s = make()
    say(f" | alone 27 {show(s, 2027)} 26 {show(s)}")


JOBS = {
    "high": [
        (h, lambda say, h=h: routes(everyones(h), HIGH, say))
        for h in ("variable", "helper")
    ],
    "high2": [
        (h, lambda say, h=h: routes(everyones(h, 0.5), HIGH, say))
        for h in ("variable", "helper")
    ],
    "gift": [
        ("partner", lambda say: made(without_input("gift_aid", 0.03), GIVES, say)),
        ("elector", lambda say: made(without_input("gift_aid", 0.03), ELECTOR_GIVES, say)),
    ],
    "claim": [
        ("off", lambda say: made(without_input("would_claim_marriage_allowance", 0.03, False), WITHIN, say)),
        ("unmarried", lambda say: made(unmarried, OLDER, say)),
    ],
    "both let": [("gap", lambda say: made(gap("variable"), BOTH_LET, say, False))],
    "both let2": [("nopay", lambda say: made(without_pay("variable", 0.5), BOTH_LET, say, False))],
    "charged": [("gap", lambda say: made(gap("variable"), CHARGED, say))],
    "charged2": [("nopay", lambda say: made(without_pay("variable", 0.5), CHARGED, say))],
    "limits": [("law", lambda say: limits(None, say))],
    "limits2": [("300", lambda say: limits(partner_300, say))],
    "limits3": [("p1", lambda say: limits(without_pay("variable", 0.1), say))],
    "partial": [("", partial)],
    "orders": [("gap", lambda say: orders(gap("variable"), LOWER, say))],
    "orders2": [("charged", lambda say: orders(gap("variable"), CHARGED, say))],
    "orders3": [("p1", lambda say: orders(exact_report, P1, say))],
    "years": [
        ("p1", lambda say: years(exact_report, P1, say)),
        ("gap", lambda say: years(gap("variable"), LOWER, say)),
    ],
}


def child(name, k, path):
    def say(text):
        with open(path, "a") as f:
            f.write(text)

    start = time.time()
    try:
        JOBS[name][k][1](say)
    except BaseException as e:
        say(f" ERROR {type(e).__name__} {str(e)[:120]}")
    say(f" ({time.time() - start:.0f}s)")


@pytest.mark.parametrize("name", JOBS)
def test_probe(name):
    lines = []
    context = multiprocessing.get_context("fork")
    for k, (label, _) in enumerate(JOBS[name]):
        path = tempfile.mktemp()
        open(path, "w").close()
        p = context.Process(target=child, args=(name, k, path))
        p.start()
        p.join(400)
        if p.is_alive():
            p.kill()
            p.join()
        lines.append(f"E   ZZ {name} [{label}] {open(path).read()}")
    pytest.fail("\n".join(lines), pytrace=False)
