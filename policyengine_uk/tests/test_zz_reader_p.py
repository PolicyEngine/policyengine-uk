"""Throwaway table for the cost-of-living payment, history and reforms, not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation

COL = "cost_of_living_means_tested_payment"
AMOUNT = "gov.treasury.cost_of_living_support.means_tested_households.amount"


def sim(years, adults, kids=(8,), bu=None, home=None, extra=None, reform=None):
    """years: the years every entry is given for. extra: {(entity, name): {var: {year: v}}}"""
    people = {}
    base = max(years)
    for i, a in enumerate(adults):
        people[f"a{i}"] = {k: {y: (v + y - base if k == "age" else v) for y in years} for k, v in a.items()}
    for i, k in enumerate(kids):
        people[f"k{i}"] = {"age": {y: max(0, k + y - base) for y in years}}
    s = {
        "people": people,
        "benunits": {"b": {"members": list(people), **{k: {y: v for y in years} for k, v in (bu or {}).items()}}},
        "households": {"h": {"members": list(people), **{k: {y: v for y in years} for k, v in (home or {}).items()}}},
    }
    for (entity, name), values in (extra or {}).items():
        for k, v in values.items():
            s[entity][name].setdefault(k, {}).update(v)
    return Simulation(situation=s, reform=reform)


def val(s, name, y):
    try:
        return round(float(np.asarray(s.calculate(name, y)).sum()), 2)
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:60]}"


TC = {"age": 35, "weekly_hours": 30, "employment_income": 12000, "child_tax_credit_reported": 1, "working_tax_credit_reported": 1}
NOUC = {"would_claim_uc": False}



def test_table():
    out = []
    LONE = {**TC, "weekly_hours": 0, "working_tax_credit_reported": 0}

    def row(label, s, y=2023):
        names = [COL, "child_tax_credit", "working_tax_credit", "pension_credit", "scottish_child_payment", "tax_free_childcare", "tv_licence", "household_net_income"]
        out.append(f"H {label}: " + " ".join(f"{n[:12]}={val(s, n, y)}" for n in names))

    for before, now in ((24000, 25600), (25000, 26500), (25400, 27500), (26000, 26000), (23000, 25500)):
        row(f"pay {before} then {now}, both years entered", sim([2022, 2023], [LONE], bu=NOUC, extra={("people", "a0"): {"employment_income": {2022: before}}}))
        row(f"pay {now}, 2023 entered", sim([2023], [LONE], bu=NOUC))
    two = {"age": 34, "weekly_hours": 30, "employment_income": 0}
    for pay in (26000, 27500):
        row(f"couple pay {pay}, 2023 entered", sim([2023], [{**LONE, "employment_income": pay}, {"age": 34}], bu=NOUC))
        row(f"two children couple pay {pay + 8000}, 2023 entered", sim([2023], [{**LONE, "employment_income": pay + 8000}, {"age": 34}], kids=(8, 10), bu=NOUC))
    row("single worker 30h pay 15000, 2023 entered", sim([2023], [{"age": 35, "weekly_hours": 30, "employment_income": 15000, "working_tax_credit_reported": 1}], kids=(), bu=NOUC))
    row("single worker 30h pay 13500 then 15000, both", sim([2022, 2023], [{"age": 35, "weekly_hours": 30, "employment_income": 15000, "working_tax_credit_reported": 1}], kids=(), bu=NOUC, extra={("people", "a0"): {"employment_income": {2022: 13500}}}))
    for before, now in ((9200, 10100), (9600, 10100)):
        PC = {"age": 75, "state_pension": now}
        row(f"pensioner {before} then {now}, both", sim([2022, 2023], [PC], kids=(), bu={"would_claim_pc": True}, extra={("people", "a0"): {"state_pension": {2022: before}}}))
        row(f"pensioner {now}, 2023 entered", sim([2023], [PC], kids=(), bu={"would_claim_pc": True}))
        row(f"pensioner {before} then {now}, age and claim for 2023", sim([2023], [PC], kids=(), bu={"would_claim_pc": True}, extra={("people", "a0"): {"state_pension": {2022: before}}}))
    row("pay 26500, 2023 entered, amount 0", sim([2023], [{**LONE, "employment_income": 26500}], bu=NOUC, reform={AMOUNT: {"2023": 0}}))
    row("pay 26500, 2023 entered, amount 450", sim([2023], [{**LONE, "employment_income": 26500}], bu=NOUC, reform={AMOUNT: {"2023": 450}}))
    A = {"age": 42, "weekly_hours": 10, "employment_income": 10000, "child_tax_credit_reported": 1}
    row("Scottish couple 10000+16552", sim([2022, 2023], [A, {**A, "employment_income": 16552, "child_tax_credit_reported": 0}], kids=(4,), bu=NOUC, home={"region": "SCOTLAND"}))
    row("Scottish couple 9600.02+14508.06", sim([2022], [{**A, "employment_income": 9600.02}, {**A, "employment_income": 14508.06, "child_tax_credit_reported": 0}], kids=(4,), bu=NOUC, home={"region": "SCOTLAND"}), 2022)
    row("age 77, 30 hours, pension 7892", sim([2024], [{"age": 77, "weekly_hours": 30, "state_pension": 7892, "working_tax_credit_reported": 1}], kids=(), bu={"would_claim_pc": True, **NOUC}), 2024)
    row("28360 lone CTC", sim([2024], [{**LONE, "employment_income": 28360, "child_tax_credit_reported": 1}], kids=(5,), bu=NOUC), 2024)
    pytest.fail("\n".join(out), pytrace=False)
