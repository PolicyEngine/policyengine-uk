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

    def add(label, s, ys=(2022, 2023)):
        out.append(f"C {label}: " + " | ".join(
            f"{y} col={val(s, COL, y)} ctc={val(s, 'child_tax_credit', y)} wtc={val(s, 'working_tax_credit', y)} uc={val(s, 'universal_credit', y)} pc={val(s, 'pension_credit', y)}" for y in ys))

    add("2023 only", sim([2023], [TC], bu=NOUC), (2023,))
    add("both years", sim([2022, 2023], [TC], bu=NOUC))
    add("2023 + 2022 pay only", sim([2023], [TC], bu=NOUC, extra={("people", "a0"): {"employment_income": {2022: 11000}}}))
    add("2023 + 2022 region only", sim([2023], [TC], bu=NOUC, extra={("households", "h"): {"region": {2022: "WALES", 2023: "WALES"}}}))
    add("2023 + 2022 age only", sim([2023], [TC], bu=NOUC, extra={("people", "a0"): {"age": {2022: 34}}}))
    add("2023 + 2022 would_claim_uc only", sim([2023], [TC], bu=NOUC, extra={("benunits", "b"): {"would_claim_uc": {2022: False}}}))
    add("2022 only", sim([2022], [TC], bu=NOUC))
    add("2021 only", sim([2021], [TC], bu=NOUC))
    add("2024 only", sim([2024], [TC], bu=NOUC))
    UC = {"age": 35, "employment_income": 12000}
    add("UC 2023 only", sim([2023], [UC], bu={"would_claim_uc": True}), (2023,))
    add("UC both", sim([2022, 2023], [UC], bu={"would_claim_uc": True}))
    add("UC 2023 + 2022 pay", sim([2023], [UC], bu={"would_claim_uc": True}, extra={("people", "a0"): {"employment_income": {2022: 11500}}}))
    add("UC 2023, no claim entry", sim([2023], [UC]), (2023,))
    add("UC 2024 only", sim([2024], [UC], bu={"would_claim_uc": True}))
    PC = {"age": 75, "state_pension": 9000}
    add("PC 2023 only", sim([2023], [PC], kids=(), bu={"would_claim_pc": True}), (2023,))
    add("PC both", sim([2022, 2023], [PC], kids=(), bu={"would_claim_pc": True}))
    add("PC 2023 + 2022 pension", sim([2023], [PC], kids=(), bu={"would_claim_pc": True}, extra={("people", "a0"): {"state_pension": {2022: 8200}}}))
    # Pay that keeps an award in 2023 but, held in cash, not in 2022.
    for pay in (25500, 26500, 27500, 28500):
        add(f"CTC only pay {pay} 2023 only", sim([2023], [{**TC, "weekly_hours": 0, "working_tax_credit_reported": 0, "employment_income": pay}], bu=NOUC), (2023,))
    for pay in (30000, 33000, 35000):
        add(f"UC pay {pay} 2023 only", sim([2023], [{**UC, "employment_income": pay}], bu={"would_claim_uc": True}, home={"rent": 7000, "tenure_type": "RENT_FROM_COUNCIL"}), (2023,))
    for state, bu in (("tc", NOUC), ("out in 2022", NOUC), ("out in 2023", NOUC)):
        for amount in (0, 1000, 200):
            ad = dict(TC)
            ex = {}
            if state == "out in 2022":
                ex = {("people", "a0"): {"employment_income": {2022: 60000}}}
            if state == "out in 2023":
                ex = {("people", "a0"): {"employment_income": {2023: 60000}}}
            add(f"reform amount {amount} {state}", sim([2022, 2023], [ad], bu=bu, extra=ex, reform={AMOUNT: {"2023": amount}}), (2023,))
    T = "gov.dwp.tax_credits."
    R = {
        "none": None,
        "rate 0": {T + "means_test.income_reduction_rate": {"2024": 0}},
        "rate 1": {T + "means_test.income_reduction_rate": {"2024": 1}},
        "rate .55": {T + "means_test.income_reduction_rate": {"2024": 0.55}},
        "basic 3000": {T + "working_tax_credit.elements.basic": {"2024": 3000}},
        "basic 0": {T + "working_tax_credit.elements.basic": {"2024": 0}},
        "threshold inf": {T + "means_test.income_threshold": {"2024": float("inf")}},
        "low>high": {T + "means_test.income_threshold": {"2024": 25000}},
        "coverage .85": {T + "working_tax_credit.elements.childcare_coverage": {"2024": 0.85}},
        "cap 250": {T + "working_tax_credit.elements.childcare_1": {"2024": 250}},
        "cap inf": {T + "working_tax_credit.elements.childcare_1": {"2024": float("inf")}},
        "min 0": {T + "min_benefit": {"2024": 0}},
        "limit off": {T + "child_tax_credit.limit.child_count": {"2024": float("inf")}},
    }
    for label, reform in R.items():
        got = []
        for pay in (9000, 17500, 22000, 34000):
            s = sim([2024], [{**TC, "employment_income": pay}], kids=(12, 5, 4), bu=NOUC, reform=reform,
                    extra={("people", "k1"): {"childcare_expenses": {2024: 10000}}})
            got.append(f"{val(s, 'working_tax_credit', 2024)}+{val(s, 'child_tax_credit', 2024)}")
        out.append(f"R {label}: " + " ; ".join(got))
    for hours in (0, 16, 30):
        got = []
        for pay in (17500, 22000, 19995, 28360, 28362.2, 28362.21):
            s = sim([2024], [{**TC, "employment_income": pay, "weekly_hours": hours, "working_tax_credit_reported": int(hours > 0)}], bu=NOUC)
            got.append(f"{pay}: {val(s, 'working_tax_credit', 2024)}+{val(s, 'child_tax_credit', 2024)}")
        out.append(f"E hours {hours}: " + " ; ".join(got))
    pytest.fail("\n".join(out), pytrace=False)
