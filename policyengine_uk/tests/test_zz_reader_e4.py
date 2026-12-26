"""Throwaway probes, not for merging."""

import io

import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Scenario, Simulation
from policyengine_uk.system import system

PREV, CUR, REL = (f"tax_credits_{x}_income" for x in ("previous_year", "current_year", "relevant"))
MODEL = PREV in system.variables


def home(*fams, year=2024, country="ENGLAND", bday=None, scenario=None, **house):
    people, units = {}, {}
    for i, (adults, unit, kids) in enumerate(fams):
        adults = adults if isinstance(adults, list) else [adults]
        names = []
        for j, a in enumerate(adults):
            names.append(f"a{i}_{j}")
            people[names[-1]] = {"age": {year: 35}, **({"child_tax_credit_reported": {year: 1}} if j == 0 else {}), **{k: v if isinstance(v, dict) else {year: v} for k, v in a.items()}}
        for j, age in enumerate(kids):
            names.append(f"k{i}_{j}")
            people[names[-1]] = {"age": {year: age}}
        if bday is not None:
            for n in names:
                people[n]["months_since_last_birthday"] = {year: bday}
        units[f"f{i}"] = {"members": names, "would_claim_CTC": {year: True}, "would_claim_WTC": {year: True}, "would_claim_uc": {year: False},
            **{k: v if isinstance(v, dict) else {year: v} for k, v in unit.items() if v is not None and (k != PREV or MODEL)}}
    s = {"people": people, "benunits": units, "households": {"h": {"members": list(people), "country": {year: country}, **{k: {year: v} for k, v in house.items()}}}}
    return Simulation(situation=s, **({"scenario": scenario} if scenario else {}))


def show(sim, year=2024, *names):
    out = []
    for n in names or ("child_tax_credit", "working_tax_credit"):
        if n in system.variables:
            out.append(f"{n[:22]}={[round(float(x), 2) for x in sim.calculate(n, year)]}")
    return " ".join(out)


W = {"hours_worked": 1560, "working_tax_credit_reported": 1}


def table(rows):
    lines = []
    for name, f in rows:
        try:
            lines.append(f"Q {name}: {f()}")
        except Exception as e:
            lines.append(f"Q {name}: ERROR {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(lines), pytrace=False)


def lone(pay, prev=None, year=2024, kids=(8,), cur=None, country="ENGLAND", bday=None, unit=None, scenario=None, **a):
    return home(({"employment_income": pay, **a}, {PREV: prev, CUR: cur, **(unit or {})}, kids), year=year, country=country, bday=bday, scenario=scenario)


def test_more():
    P = "gov.dwp.tax_credits.means_test."
    B = "gov.hmrc.income_tax.rates.uk[0].rate"
    def ref(ch):
        s = Simulation(situation=SIT[0], reform={k: {"2020-01-01.2100-12-31": v} for k, v in ch.items()})
        return show(s, 2024, CUR, REL, "child_tax_credit")
    a = {"age": {2024: 35}, "employment_income": {2024: 29000}, "gift_aid": {2024: 150}, "child_tax_credit_reported": {2024: 1}}
    SIT = [{"people": {"a": a, "k": {"age": {2024: 8}}}, "benunits": {"f": {"members": ["a", "k"], PREV: {2024: 10000}, "would_claim_uc": {2024: False}}}, "households": {"h": {"members": ["a", "k"]}}}]
    rows = [("base", lambda: ref({})), ("rise 10000", lambda: ref({P + "income_rise_disregard": 10000})), ("rise 10000 rate 25%", lambda: ref({P + "income_rise_disregard": 10000, B: 0.25})), ("rise 0", lambda: ref({P + "income_rise_disregard": 0}))]
    for pay in (0, 5000):
        for other in (14000, 19000, 24000, 27000):
            for d in (None, -6000, 6000):
                rows.append((f"tenant {pay} other {other} prev {d}", lambda pay=pay, other=other, d=d: show(home(({"employment_income": pay, "housing_benefit_reported": 1}, {}, ()), ({"employment_income": other, **W}, {PREV: None if d is None else other + d}, (8,)), rent=6000, tenure_type="RENT_FROM_COUNCIL"), 2024, "tax_credits", "housing_benefit", "council_tax_benefit")))
    table(rows)
