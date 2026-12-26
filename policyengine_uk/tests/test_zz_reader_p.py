"""Throwaway table, not for merging."""

from math import ceil, floor

import numpy as np
import pytest

from policyengine_uk import Simulation

COL = "cost_of_living_means_tested_payment"
AMOUNT = "gov.treasury.cost_of_living_support.means_tested_households.amount"
NAMES = ["child_tax_credit", "working_tax_credit", COL, "scottish_child_payment", "tax_free_childcare",
         "housing_benefit", "council_tax_benefit", "pension_credit", "universal_credit", "tv_licence", "household_net_income"]
NOUC = {"would_claim_uc": False}


def sim(years, adults, kids=(8,), bu=None, home=None, extra=None, reform=None):
    people, base = {}, max(years)
    for i, a in enumerate(adults):
        people[f"a{i}"] = {k: {y: (v + y - base if k == "age" else v) for y in years} for k, v in a.items()}
    for i, k in enumerate(kids):
        k = k if isinstance(k, dict) else {"age": k}
        people[f"k{i}"] = {n: {y: (max(0, v + y - base) if n == "age" else v) for y in years} for n, v in k.items()}
    s = {"people": people,
         "benunits": {"b": {"members": list(people), **{k: {y: v for y in years} for k, v in (bu or {}).items()}}},
         "households": {"h": {"members": list(people), **{k: {y: v for y in years} for k, v in (home or {}).items()}}}}
    for (entity, name), values in (extra or {}).items():
        for k, v in values.items():
            s[entity][name].setdefault(k, {}).update(v)
    return Simulation(situation=s, reform=reform)


def val(s, name, y):
    try:
        return round(float(np.asarray(s.calculate(name, y)).sum()), 2)
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:70]}"


def row(label, s, y, names=NAMES):
    return f"{label}: " + " ".join(f"{n[:9]}={val(s, n, y)}" for n in names)


LONE = {"age": 35, "weekly_hours": 0, "child_tax_credit_reported": 1}
W30 = {"age": 35, "weekly_hours": 30, "working_tax_credit_reported": 1, "child_tax_credit_reported": 1}


def test_table():
    out = []
    # The description's table and examples
    for pay in (28360, 0, 17500, 22000):
        out.append(row(f"D lone CTC pay {pay} 2024", sim([2024], [{**LONE, "employment_income": pay}], kids=(8 if pay in (17500, 22000) else 5,), bu=NOUC), 2024))
    out.append(row("D single 30h 2024", sim([2024], [{"age": 35, "weekly_hours": 30, "working_tax_credit_reported": 1}], kids=(), bu=NOUC), 2024))
    for costs, y in (((5201,), 2024), ((10400,), 2024), ((10400, 10400), 2024), ((20800, 20800), 2023)):
        kids = [{"age": 5, "childcare_expenses": c} for c in costs]
        out.append(row(f"D care {costs} {y}", sim([y], [W30], kids=kids, bu=NOUC), y, ["WTC_childcare_element"]))
    out.append(row("D care on claimant 20800", sim([2024], [{**W30, "childcare_expenses": 20800}], kids=(5, 5), bu=NOUC), 2024, ["WTC_childcare_element"]))
    A = {"age": 42, "weekly_hours": 10, "child_tax_credit_reported": 1}
    B = {"age": 42, "weekly_hours": 10}
    SC = {"region": "SCOTLAND"}
    out.append(row("D Scottish 10000+16552, 2023", sim([2022, 2023], [{**A, "employment_income": 10000}, {**B, "employment_income": 16552}], kids=(4,), bu=NOUC, home=SC), 2023))
    out.append(row("D  same, its 2022", sim([2022, 2023], [{**A, "employment_income": 10000}, {**B, "employment_income": 16552}], kids=(4,), bu=NOUC, home=SC), 2022))
    out.append(row("D Scottish 9600.02+14508.06, 2022", sim([2022], [{**A, "employment_income": 9600.02}, {**B, "employment_income": 14508.06}], kids=(4,), bu=NOUC, home=SC), 2022))
    out.append(row("D age 77 30h pension 7892", sim([2024], [{"age": 77, "weekly_hours": 30, "state_pension": 7892, "working_tax_credit_reported": 1}], kids=(), bu={"would_claim_pc": True, **NOUC}), 2024))
    out.append(row("D split pay with TFC 2024", sim([2024], [{**A, "employment_income": 10000}, {**B, "employment_income": 18362.22}], kids=({"age": 5, "childcare_expenses": 10000},), bu=NOUC, home=SC), 2024))
    for y in (2025, 2026):
        out.append(row(f"D {y}", sim([y], [{**W30, "employment_income": 12000}], kids=(5,)), y))
    # The four findings of the earlier review
    F = ["child_tax_credit", COL, "universal_credit", "pension_credit", "household_net_income"]
    dob = {"date_of_birth": 20150115}
    kid = {"age": 8, **dob}
    out.append(row("1 dob, TC", sim([2023], [{**LONE, "employment_income": 12000}], kids=(kid,), bu=NOUC), 2023, F))
    out.append(row("1 dob, UC", sim([2023], [{"age": 35, "employment_income": 12000}], kids=(kid,), bu={"would_claim_uc": True}), 2023, F))
    out.append(row("1 dob, pensioner", sim([2023], [{"age": 75, "date_of_birth": 19480115, "state_pension": 9000}], kids=(), bu={"would_claim_pc": True}), 2023, F))
    out.append(row("1 dob, single 60000", sim([2023], [{"age": 35, "date_of_birth": 19880115, "employment_income": 60000}], kids=()), 2023, F))
    out.append(row("2 pay 25600, 2023 only", sim([2023], [{**LONE, "employment_income": 25600}], bu=NOUC), 2023, F))
    out.append(row("2 pay 24000 then 25600", sim([2022, 2023], [{**LONE, "employment_income": 25600}], bu=NOUC, extra={("people", "a0"): {"employment_income": {2022: 24000}}}), 2023, F))
    for name, v in (("state_pension", 8200), ("age", 74)):
        out.append(row(f"3 pensioner + 2022 {name}", sim([2023], [{"age": 75, "state_pension": 9000}], kids=(), bu={"would_claim_pc": True}, extra={("people", "a0"): {name: {2022: v}}}), 2023, F))
    out.append(row("3 TC family + 2022 would_claim_uc", sim([2023], [{**LONE, "employment_income": 12000}], bu=NOUC, extra={("benunits", "b"): {"would_claim_uc": {2022: False}}}), 2023, F))
    for a in (0, 200, 1000):
        for pay in (12000, 26500, 60000):
            out.append(row(f"4 amount {a} pay {pay}", sim([2023], [{**LONE, "employment_income": pay}], bu=NOUC, reform={AMOUNT: {"2023": a}}), 2023, [COL]))
    # Families whose award daily rounding newly brings to 26 pounds, 2023-24.
    # Penny amounts from the regulations: daily rate up to the penny x 366.
    def day(x):
        return ceil(round(x * 100 / 366, 6)) * 366

    CH, FAM, BASIC, H30, TWO = 3235, 545, 2280, 950, 2340
    def cc(c):
        return ceil(round(0.7 * min(ceil(c / 52) * 5200, 25_00 * 366), 6)) if c else 0
    def cc_old(c):
        return round(0.7 * min(c, 9100) * 100) if c else 0
    N = ["child_tax_credit", "working_tax_credit", COL, "scottish_child_payment", "tax_free_childcare", "housing_benefit", "council_tax_benefit", "household_net_income"]
    for care in (0, 1000, 1700, 2400, 3125, 3900, 4600, 6000, 10000):
        for region in ("LONDON", "SCOTLAND") if care in (0, 3125, 10000) else ("LONDON",):
            # CTC only: the couple works 10 hours each
            pay = (1872500 + floor((day(CH) - 2600) / 0.41)) / 100
            k = {"age": 4, **({"childcare_expenses": care} if care else {})}
            s = sim([2022, 2023], [{**A, "employment_income": 10000}, {**B, "employment_income": round(pay - 10000, 2)}], kids=(k,), bu=NOUC, home={"region": region})
            out.append(row(f"N CTC only care {care} {region[:3]} [2022 ctc {val(s, 'child_tax_credit', 2022)}]", s, 2023, N))
            # WTC as well: the couple works 30 hours and 16 hours
            wtc = day(BASIC) + day(H30) + day(TWO) + cc(care)
            pay = (max(1872500, 745500 + ceil(wtc / 0.41)) + floor((day(CH) - 2600) / 0.41)) / 100
            s = sim([2022, 2023], [{**W30, "employment_income": round(pay - 10000, 2)}, {"age": 34, "weekly_hours": 16, "employment_income": 10000}], kids=(k,), bu=NOUC, home={"region": region})
            out.append(row(f"N WTC+CTC pay {pay} care {care} {region[:3]} [2022 tc {val(s, 'child_tax_credit', 2022)}+{val(s, 'working_tax_credit', 2022)}]", s, 2023, N))
    for rent in (0, 9000):
        home = {"region": "NORTH_WEST", "tenure_type": "RENT_FROM_COUNCIL", "rent": rent} if rent else {"region": "NORTH_WEST"}
        wtc = day(BASIC) + day(H30)
        pay = (745500 + floor((wtc - 2600) / 0.41)) / 100
        s = sim([2022, 2023], [{"age": 35, "weekly_hours": 30, "working_tax_credit_reported": 1, "housing_benefit_reported": int(rent > 0), "employment_income": pay}], kids=(), bu=NOUC, home=home)
        out.append(row(f"N single WTC pay {pay} rent {rent} [2022 {val(s, 'working_tax_credit', 2022)}]", s, 2023, N))
        for nk in (1, 2, 4):
            pay = (1872500 + floor((nk * day(CH) - 2600) / 0.41)) / 100
            s = sim([2022, 2023], [{**LONE, "housing_benefit_reported": int(rent > 0), "employment_income": pay}], kids=(4, 3, 9, 10)[:nk], bu=NOUC, home=home)
            out.append(row(f"N lone CTC pay {pay} kids {nk} rent {rent} [2022 {val(s, 'child_tax_credit', 2022)}]", s, 2023, N))
    pytest.fail("\n".join(out), pytrace=False)
