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




import traceback


def test_table():
    out = []
    LONE = {**TC, "weekly_hours": 0, "working_tax_credit_reported": 0}

    def row(label, make, y=2023, names=(COL, "child_tax_credit", "working_tax_credit", "pension_credit", "universal_credit", "household_net_income")):
        got = []
        for n in names:
            try:
                got.append(f"{n[:12]}={round(float(np.asarray(make().calculate(n, y)).sum()), 2)}")
            except Exception as e:
                last = [f"{f.name}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__) if "policyengine_uk" in f.filename][-4:]
                got.append(f"{n[:12]}={type(e).__name__} {str(e)[:110]} {last}")
        out.append(f"H {label}: " + " ".join(got))

    for before, now in ((24000, 25600), (25000, 26500), (25400, 27500), (26000, 26000), (23900, 25500)):
        L = {**LONE, "employment_income": now}
        row(f"lone pay {before} then {now}, both years entered", lambda: sim([2022, 2023], [L], bu=NOUC, extra={("people", "a0"): {"employment_income": {2022: before}}}))
        row(f"lone pay {now}, 2023 entered", lambda: sim([2023], [L], bu=NOUC))
    # A date of birth on one member, entries for 2023 only.
    C = {**TC}
    def dob(who, date, y=2023, bu=NOUC, adult=C, kids=(8,), years=None):
        return lambda: sim(years or [y], [adult], kids=kids, bu=bu, extra={("people", who): {"date_of_birth": {y: date}}})
    names = (COL, "child_tax_credit", "household_net_income")
    row("tax credit family, child of 8 born 15 Jan 2015", dob("k0", 20150115), 2023, names)
    row("same, 2022-23", dob("k0", 20140115, 2022), 2022, names)
    row("same, 2024-25", dob("k0", 20160115, 2024), 2024, names)
    row("adult of 35 born 15 Jan 1988", dob("a0", 19880115), 2023, names)
    row("UC family, child born 15 Jan 2015", dob("k0", 20150115, bu={"would_claim_uc": True}, adult={"age": 35, "employment_income": 12000}), 2023, names)
    row("pensioner of 75 born 15 Jan 1948", dob("a0", 19480115, bu={"would_claim_pc": True}, adult={"age": 75, "state_pension": 9000}, kids=()), 2023, names)
    row("high earner 60000 single born 15 Jan 1988", dob("a0", 19880115, adult={"age": 35, "employment_income": 60000}, kids=()), 2023, names)
    row("both years, date of birth both", lambda: sim([2022, 2023], [C], bu=NOUC, extra={("people", "k0"): {"date_of_birth": {2022: 20150115, 2023: 20150115}}}), 2023, names)
    row("months_since_last_birthday 5", lambda: sim([2023], [C], bu=NOUC, extra={("people", "k0"): {"months_since_last_birthday": {2023: 5}}}), 2023, names)
    row("region only", lambda: sim([2023], [C], bu=NOUC, home={"region": "WALES"}), 2023, names)
    pytest.fail("\n".join(out), pytrace=False)
