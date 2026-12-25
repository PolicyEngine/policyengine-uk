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


HOWS = ["variable", "helper", "set", "drop", "measured"]
JOBS = {
    "report": [
        ("P1", lambda say: say(supplied(exact_report, P1))),
        ("P2", lambda say: say(supplied(on_route, P2))),
    ],
    "table": [
        ("300", lambda say: say(supplied(partner_300, OLDER))),
        ("11000", lambda say: say(supplied(gap("variable"), LANDLORD))),
        ("10900", lambda say: say(supplied(gap("variable"), LOWER))),
    ],
    "table2": [
        ("18%", lambda say: say(supplied(gap("variable", 0.18), LANDLORD))),
        ("260", lambda say: say(supplied(elector_260, OLDER))),
        ("80+100", lambda say: say(supplied(both_80_100, OLDER))),
    ],
    "table3": [
        ("800", lambda say: say(supplied(gap("variable"), SMALL))),
        ("1000", lambda say: say(supplied(gap("variable", 0.18), AT))),
        ("moved", lambda say: say(supplied(moved, OLDER))),
        ("credit", lambda say: say(supplied(moved, CREDIT))),
    ],
    "scots": [
        (f"{y}{r[:3]}{n}", lambda say, y=y, r=r, p=p, f=f: made(f, p, say, year=y, region=r))
        for y, r in [(2024, "SCOTLAND"), (2028, "WALES")]
        for n, p, f in [("p1", P1, exact_report), ("sc", SCOTS, partner_300), ("sc2", SCOTS, without_pay("variable", 1))]
    ],
    "black": [
        ("law", lambda say: blacklist(None, OLDER, say)),
        ("lawlet", lambda say: blacklist(None, LANDLORD, say)),
        ("p1", lambda say: blacklist(exact_report, P1, say)),
    ],
    "pool gap": [("", lambda say: pooled(gap("variable"), say))],
    "pool p1": [("", lambda say: pooled(exact_report, say))],
    "pool 300": [("", lambda say: pooled(partner_300, say))],
    "shared": [
        ("p1", lambda say: pooled(exact_report, say, True)),
        ("300", lambda say: pooled(partner_300, say, True)),
        ("gap", lambda say: pooled(gap("variable"), say, True)),
    ],
}
for h in HOWS:
    JOBS[f"nopay {h}"] = [
        ("P1", lambda say, h=h: made(without_pay(h), P1, say)),
        ("lets", lambda say, h=h: made(without_pay(h), PENSIONER_LETS, say)),
        ("otherlets", lambda say, h=h: made(without_pay(h), OTHER_LETS, say)),
    ]
    JOBS[f"own {h}"] = [
        ("lets", lambda say, h=h: made(without_pay(h, 0.5, True), PENSIONER_LETS, say)),
        ("more", lambda say, h=h: made(without_pay(h, 0.5), OTHER_LETS_MORE, say)),
    ]
    if h != "helper":
        JOBS[f"half {h}"] = [("P1", lambda say, h=h: made(half(h), P1, say))]
        JOBS[f"gap {h}"] = [("LOWER", lambda say, h=h: made(gap(h), LOWER, say))]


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
        p.join(170)
        if p.is_alive():
            p.kill()
            p.join()
        lines.append(f"E   ZZ {name} [{label}] {open(path).read()}")
    pytest.fail("\n".join(lines), pytrace=False)
