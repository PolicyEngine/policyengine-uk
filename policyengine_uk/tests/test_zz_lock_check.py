"""Throwaway: the checker's own figures. Not for the pull request."""

import random

import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.parameters.gov.dwp.state_pension.triple_lock.create_triple_lock import (
    UpratingYear,
    uprating_rates,
)

TL = "gov.dwp.state_pension.triple_lock"
ALWAYS = "year:2030-01-01:100"
FULL = {
    f"{TL}.include_earnings": {ALWAYS: True},
    f"{TL}.earnings_path_guarantee": {ALWAYS: False},
}
OFF_FREEZE = {f"{TL}.active": {ALWAYS: False}, f"{TL}.outturn": {"2030": 0}}


def tenths(rates):
    return {y: round(r * 1000, 6) for y, r in rates.items()}


def mine(rows):
    """Integers only. Level and path are kept as products of (1000 + n)."""
    out, lead_num, lead_den, on = {}, 1, 1, False
    # lead = path / pension, as num / den, while the guarantee runs.
    for y, (e, c, m, act, ie, ii, g, o) in rows.items():
        guard = act and g
        if not guard:
            on = False
        elif not on:
            on, lead_num, lead_den = True, 1, 1
        need = None
        if guard:
            lead_num *= 1000 + e
            lead_den *= 1000
            need = -((-(lead_num - lead_den) * 1000) // lead_den)
        if o is not None:
            r = o
        elif not act:
            r = e if e > 0 else 0
        else:
            r = m
            for use, x in ((ie, e), (ii, c), (guard, need)):
                if use and x > r:
                    r = x
        if guard:
            lead_num *= 1000
            lead_den *= 1000 + r
        out[y] = r
    return out


def test_levers_drawn_anew_each_year():
    r = random.Random(3269)
    for _ in range(20_000):
        rows = {
            y: (
                r.choice([r.randint(-60, 120), 25, 0]),
                r.choice([r.randint(-30, 120), 25, 0]),
                r.choice([-1000, -20, 0, 25, 30]),
                r.random() < 0.7,
                r.random() < 0.4,
                r.random() < 0.6,
                r.random() < 0.7,
                r.choice([None, None, None, None, r.randint(-50, 100), 0]),
            )
            for y in range(2027, 2047)
        }
        rates = uprating_rates(
            {
                y: UpratingYear(
                    e / 1000, c / 1000, m / 1000, a, ie, ii, g,
                    None if o is None else o / 1000,
                )
                for y, (e, c, m, a, ie, ii, g, o) in rows.items()
            }
        )
        assert tenths(rates) == mine(rows), rows


def test_with_the_years_earnings_included_the_guarantee_adds_nothing():
    r = random.Random(1)
    for _ in range(5_000):
        base = {
            y: dict(
                earnings=r.randint(-60, 120) / 1000,
                cpi=r.randint(-30, 120) / 1000,
                minimum_rate=r.choice([-1, -0.02, 0, 0.025]),
                include_earnings=True,
                include_inflation=r.random() < 0.5,
            )
            for y in range(2030, 2045)
        }
        assert uprating_rates(
            {y: UpratingYear(earnings_path_guarantee=True, **k) for y, k in base.items()}
        ) == uprating_rates({y: UpratingYear(**k) for y, k in base.items()})


def build(changes, route="scenario", people=None, year=2032):
    people = people or {"a": {"age": {year: 70}}}
    situation = {
        "people": people,
        "benunits": {"b": {"members": list(people)}},
        "households": {
            "h": {
                "members": list(people),
                "region": {year: "NORTHERN_IRELAND"},
                "tenure_type": {year: "OWNED_OUTRIGHT"},
            }
        },
    }
    if not changes:
        return Simulation(situation=situation)
    if route == "scenario":
        return Simulation(
            situation=situation,
            scenario=Scenario(parameter_changes=changes, applied_before_data_load=True),
        )
    return Simulation(situation=situation, reform=changes)


def rows(sim, years):
    p = sim.tax_benefit_system.parameters
    sp = p.gov.dwp.state_pension
    out = {}
    for y in years:
        out[y] = [round(p.gov.economic_assumptions.yoy_growth.triple_lock(f"{y}-01-01"), 6)] + [
            round(sp.get_child(f"{s}.amount")(f"{y}-06-01"), 6)
            for s in ("new_state_pension", "basic_state_pension", "category_d")
        ]
    return out


CASES = {
    "baseline": None,
    "full": FULL,
    "off": {f"{TL}.active": {ALWAYS: False}},
    "report P2: off and frozen in 2030": OFF_FREEZE,
    "on and frozen in 2030": {f"{TL}.outturn": {"2030": 0}},
    "off in 2031 only": {f"{TL}.active": {"2031": False}},
    "off in 2031 only, year key": {f"{TL}.active": {"year:2031-01-01:1": False}},
    "off in 2030 only, frozen": {f"{TL}.active": {"2030": False}, f"{TL}.outturn": {"2030": 0}},
    "freeze without the guarantee": {
        f"{TL}.include_inflation": {ALWAYS: False},
        f"{TL}.include_earnings": {ALWAYS: False},
        f"{TL}.minimum_rate": {ALWAYS: 0},
    },
    "double lock, guarantee left": {
        f"{TL}.include_earnings": {ALWAYS: True},
        f"{TL}.minimum_rate": {ALWAYS: 0},
    },
    "double lock, only the floor": {f"{TL}.minimum_rate": {ALWAYS: 0}},
    "full, guarantee left": {f"{TL}.include_earnings": {ALWAYS: True}},
    "off from 2027, frozen 2027": {
        f"{TL}.active": {"year:2027-01-01:100": False},
        f"{TL}.outturn": {"2027": 0},
    },
}


@pytest.mark.parametrize("name", CASES)
def test_print_rates(name):
    a = rows(build(CASES[name]), range(2027, 2037))
    if CASES[name]:
        assert a == rows(build(CASES[name], "dict"), range(2027, 2037))
    print("ZZ", name)
    for y, r in a.items():
        print("ZZ  ", y, *r)
    raise AssertionError("figures\n" + name + "\n" + "\n".join(f"{y} {r}" for y, r in a.items()))


def test_print_households():
    lines = []
    for reported in (13_000.0, 0.0):
        for name, ch in (("adjusted", None), ("full", FULL)):
            s = build(ch, people={"a": {"age": {2035: 70}, "state_pension_reported": {2035: reported}}}, year=2035)
            lines.append(("2035 report", reported, name, *[round(float(s.calculate("state_pension", y)[0]), 2) for y in (2035, 2036, 2037)]))
    couple = {
        "new": {"age": {2029: 70}, "state_pension_reported": {2029: 13_816.40}},
        "old": {"age": {2029: 85}, "state_pension_reported": {2029: 5_000.0}},
        "none": {"age": {2029: 40}},
    }
    for name, ch in (("adjusted", None), ("full", FULL), ("off, frozen", OFF_FREEZE)):
        s = build(ch, people=couple, year=2029)
        for y in (2029, 2030, 2031, 2032):
            lines.append(("three people", name, y, [round(float(v), 2) for v in s.calculate("state_pension", y)]))
    for pp in (5_000, 0):
        for name, ch in (("adjusted", None), ("full", FULL)):
            s = build(ch, people={"a": {"age": {2032: 70}, "state_pension_reported": {2032: 14_879.80}, "private_pension_income": {2032: pp}}})
            lines.append(("worked", pp, name, *[(v, round(float(s.calculate(v, 2032).sum()), 2)) for v in ("state_pension", "income_tax", "pension_credit", "household_net_income")]))
    raise AssertionError("figures\n" + "\n".join(map(str, lines)))
