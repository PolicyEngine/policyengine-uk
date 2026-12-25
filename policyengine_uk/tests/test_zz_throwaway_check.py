"""Throwaway look at households for a review. Not for merging."""

from fractions import Fraction
from math import ceil, floor

import numpy as np

from policyengine_uk import Simulation


def sim_of(families, year):
    people, benunits, households = {}, {}, {}
    for i, (members, unit, country) in enumerate(families):
        names = [f"p{i}_{j}" for j in range(len(members))]
        for name, amounts in zip(names, members):
            people[name] = {k: {year: v} for k, v in amounts.items()}
        benunits[f"b{i}"] = {"members": names, **{k: {year: v} for k, v in unit.items()}}
        households[f"h{i}"] = {"members": names, "country": {year: country}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


LINES = []
VARS = [
    "adjusted_net_income",
    "personal_allowance",
    "meets_marriage_allowance_income_conditions",
    "marriage_allowance_tax_reduction",
    "tax_band",
    "dividend_income_tax",
    "CB_HITC",
    "income_tax",
]


def show(title, families, year):
    LINES.append(f"## {title} {year}")
    try:
        sim = sim_of(families, year)
        out = {v: np.asarray(sim.calculate(v, year)) for v in VARS}
    except Exception as error:  # noqa: BLE001
        LINES.append(f"fails: {type(error).__name__} {str(error)[:200]}")
        return
    k = 0
    for i, (members, unit, country) in enumerate(families):
        for m in members:
            row = [str(out[v][k]) for v in VARS]
            LINES.append(f"{i} {country[:1]} {list(m.values())} | " + " ".join(row))
            k += 1


def test_look():
    couple = lambda a, b, c="ENGLAND": ([dict(age=40, **a), dict(age=40, **b)], dict(is_married=True), c)
    single = lambda a, c="ENGLAND": ([dict(age=40, **a)], {}, c)
    E, D, P = "employment_income", "dividend_income", "employee_pension_contributions"
    fams = [couple({E: x, P: 39_651.39, D: 14_850.27}, {}) for x in (65_536.09, 65_536.08, 65_536.10)]
    fams += [single({E: 32_223.95, D: 61_000.24}), single({E: 32_222.66, D: 61_001.40})]
    kid = dict(age=5)
    a = {"age": 45, E: 40_100.01, D: 8_999.99}
    b = {"age": 40, E: 50_100}
    unit = dict(is_married=True, child_benefit=1_100)
    fams += [([a, b, kid], unit, "ENGLAND"), ([b, a, kid], unit, "ENGLAND")]
    fams += [couple({E: 12_000.19, D: 27_346.33}, {})]
    fams += [single({D: 54_000, "other_tax_credits": 5_500})]
    fams[-1] = ([dict(age=40, dividend_income=54_000, other_tax_credits=5_500), kid], dict(child_benefit=1_100), "ENGLAND")
    fams += [single({E: 20_000, D: 30_000}), single({E: 60_000, D: 10_000}), single({E: 42_385, D: 23_000}), single({E: 95_000, D: 23_000})]
    fams += [single({E: 60_000, D: x}) for x in (21_667, 21_600, 21_700)]
    fams += [single({E: 200_000, D: x}) for x in (25_200, 25_300)]
    fams += [single({E: 60_000, D: 10_000}, "SCOTLAND"), single({E: 60_000, D: -500}), single({E: 60_000, D: 0})]
    show("review and BODY", fams, 2015)
    few = [single({E: 60_000, D: 10_000}), single({E: 20_000, D: 9_000}), single({E: 30_000})]
    for year in (2010, 2012, 2014, 2015, 2016):
        show("other years", few, year)
    print("\n".join(LINES))
    assert False
