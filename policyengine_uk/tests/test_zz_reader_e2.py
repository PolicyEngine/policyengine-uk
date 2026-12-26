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


def test_description():
    T = "targeted_childcare_entitlement"
    X = "extended_childcare_entitlement"
    child = {"would_claim_targeted_childcare": True, "would_claim_extended_childcare": True}
    g = dict(hours_worked=1040, working_tax_credit_reported=1, statutory_sick_pay=0)
    rows = [
        ("sick prev none", lambda: show(lone(20000, statutory_sick_pay=1000))),
        ("sick prev 20000", lambda: show(lone(20000, 20000, statutory_sick_pay=1000))),
        *[(f"issue {a}/{b}", lambda a=a, b=b: show(lone(b, a, **W), 2024, "tax_credits")) for a, b in ((20000, 24000), (24000, 20000), (None, 24000), (None, 20000))],
        *[(f"childcare gift={gift} prev={p}", lambda gift=gift, p=p: show(lone(13750, p, kids=(2,), bday=7, unit=child, gift_aid=gift, **g), 2024, REL, "working_tax_credit", T, X)) for gift in (0, 160) for p in (None, 17500)],
        *[(f"childcare default birthday prev={p}", lambda p=p: show(lone(13750, p, kids=(2,), unit=child, **g), 2024, T, X)) for p in (None, 17500)],
        *[(f"27200 prev={p}", lambda p=p: show(lone(27200, p))) for p in (None, 29700)],
        *[(f"70 {c} {b} prev={p}", lambda c=c, b=b, p=p: show(lone(b, p, age=70, country=c), 2024, "child_tax_credit", "winter_fuel_allowance", "pension_age_winter_heating_payment")) for c in ("ENGLAND", "SCOTLAND") for b, p in ((30500, None), (30500, 28000), (28000, None), (28000, 31000))],
        *[(f"colp prev={p}", lambda p=p: show(lone(27500, p, year=2023, statutory_sick_pay=1500), 2023, "cost_of_living_means_tested_payment", "tax_credits")) for p in (None, 25000)],
        ("3350", lambda: show(home(({"employment_income": 21000}, {CUR: 21000}, (8,)), ({"employment_income": 21000}, {}, (8,))), 2024, CUR, "child_tax_credit")),
        *[(f"22000 prev={p}", lambda p=p: show(lone(22000, p))) for p in (None, 22001, 22005, 22009)],
        *[(f"22000 pension 2000 prev={p}", lambda p=p: show(lone(22000, p, employee_pension_contributions=2000))) for p in (None, 30000)],
        *[(f"2015 rise all prev={p}", lambda p=p: show(lone(24500, p, year=2015, employee_pension_contributions=2000, gift_aid=400), 2015, REL, "child_tax_credit")) for p in (None, 17000)],
        *[(f"tenant prev={p}", lambda p=p: show(home(({"employment_income": 9000, "housing_benefit_reported": 1, **W}, {}, ()), ({"employment_income": 24000, **W}, {PREV: p}, (8,)), rent=6000, tenure_type="RENT_FROM_COUNCIL"), 2024, "tax_credits", "housing_benefit")) for p in (None, 20000)],
    ]
    table(rows)


def test_review_rows():
    rows = []
    for pay, gift, pen, cur, prevs in ((22000, 240, 0, None, (22000, 28000)), (22000, 160, 2000, None, (30000,)), (26000, 0, 4000, 22000, (22000,)), (26000, 400, 4000, 21500, (24000, 24000.01, 19000, 18999.99))):
        for p in (None, *prevs):
            rows.append((f"pay={pay} gift={gift} pen={pen} cur={cur} prev={p}", lambda pay=pay, gift=gift, pen=pen, cur=cur, p=p: show(lone(pay, p, cur=cur, gift_aid=gift, employee_pension_contributions=pen), 2024, CUR, REL, "child_tax_credit")))
    table(rows)


def test_two_families_dataset_years():
    a = {"employment_income": 22000, "gift_aid": 160, "employee_pension_contributions": 2000}
    V = (CUR, REL, "child_tax_credit")

    def after(first, second, **k):
        return show(home((a, first, (8,)), (a, second, (8,)), **k), 2024, *V)

    def csv(**extra):
        d = {"person_id__2023": [1, 2], "person_benunit_id__2023": [1, 2], "person_household_id__2023": [1, 1], "age__2023": [35, 36],
             "employment_income__2023": [22000.37, 22000], "employment_income__2024": [23000.11, 23000], "gift_aid__2023": [160, 160], "gift_aid__2024": [80, 80], "employee_pension_contributions__2023": [2000, 2000], **extra}
        if not MODEL:
            d = {k: v for k, v in d.items() if PREV not in k}
        one = Simulation(dataset=pd.DataFrame(d))
        out = []
        r = [show(one, y, CUR, REL, PREV) for y in (2023, 2024, 2025)]
        two = Simulation(dataset=pd.read_csv(io.StringIO(one.to_input_dataframe().to_csv(index=False))))
        q = [show(two, y, CUR, REL, PREV) for y in (2023, 2024, 2025)]
        fresh = Simulation(dataset=pd.DataFrame(d))
        three = Simulation(dataset=pd.read_csv(io.StringIO(fresh.to_input_dataframe().to_csv(index=False))))
        t = [show(three, y, CUR, REL, PREV) for y in (2023, 2024, 2025)]
        return f"same={r == q == t} {r}" + ("" if r == q == t else f" RELOADED {q} FRESH {t}")

    def later(cur_years, prev_years):
        s = home(({"employment_income": {2023: 22000, 2024: 22000}, "gift_aid": {2023: 160, 2024: 160}, "age": {2023: 35, 2024: 36}}, {CUR: cur_years or None, PREV: prev_years or None}, (8,)), year=2023)
        return " | ".join(show(s, y, CUR, REL) for y in (2023, 2024))

    def setter():
        s = home((a, {}, (8,)))
        one = show(s, 2024, REL)
        if MODEL:
            s.set_input(PREV, 2024, np.array([30000.0]))
        s.delete_arrays(REL) if MODEL else None
        s2 = home((a, {}, (8,)))
        if MODEL:
            s2.set_input(PREV, 2024, np.array([30000.0]))
        s2.set_input(CUR, 2024, np.array([19800.0]))
        c = s2.clone()
        b = s2.get_branch("x")
        return one + " " + show(s, 2024, REL) + " cur entered: " + show(s2, 2024, *V) + " clone " + show(c, 2024, *V) + " branch " + show(b, 2024, *V)

    def mtr(cur):
        s = lone(22000, 21000, cur=cur, gift_aid=160, employee_pension_contributions=2000)
        return show(s, 2024, "marginal_tax_rate", "household_net_income", REL)

    table([
        ("neither", lambda: after({}, {})), ("first prev", lambda: after({PREV: 30000}, {})), ("second prev", lambda: after({}, {PREV: 30000})),
        ("both prev", lambda: after({PREV: 30000}, {PREV: 0})), ("first cur", lambda: after({CUR: 19800}, {})), ("first cur, second prev", lambda: after({CUR: 19800}, {PREV: 30000})),
        ("first cur+prev", lambda: after({CUR: 19800, PREV: 30000}, {})), ("both cur, first prev", lambda: after({CUR: 19800, PREV: 30000}, {CUR: 19800})),
        ("csv none", lambda: csv()), ("csv prev 2023", lambda: csv(**{f"{PREV}__2023": [30000, -1]})), ("csv prev 2024", lambda: csv(**{f"{PREV}__2024": [30000, -1]})),
        ("csv cur+prev 2023", lambda: csv(**{f"{PREV}__2023": [30000, -1], f"{CUR}__2023": [19800, 19800]})),
        ("later prev23", lambda: later(None, {2023: 30000})), ("later cur23 prev24", lambda: later({2023: 21800}, {2024: 30000})), ("later cur23 prev both", lambda: later({2023: 21800}, {2023: 18000, 2024: 18000})),
        ("set_input", setter), ("mtr", lambda: mtr(None)), ("mtr cur entered", lambda: mtr(19800)),
        ("negative prev -5", lambda: show(lone(22000, -5), 2024, REL)), ("nothing both", lambda: show(lone(0, 0), 2024, REL, "child_tax_credit")),
        ("gift above pay", lambda: show(lone(500, 3000, gift_aid=800), 2024, REL)), ("big pennies", lambda: show(lone(131072.13, 140000.55), 2024, REL)),
        *[(f"year {y}", lambda y=y: show(lone(20000, 14000, year=y), y, REL, "tax_credits")) for y in (2012, 2013, 2014, 2025, 2030)],
        *[(f"year {y} no entry", lambda y=y: show(lone(20000, None, year=y), y, CUR, "tax_credits")) for y in (2012, 2014, 2025)],
        ("reform 10,000 rise and 25% rate", lambda: show(lone(29000, 10000, gift_aid=150, scenario=Scenario(parameter_changes={**({"gov.dwp.tax_credits.means_test.income_rise_disregard": {"2024-01-01": 10000}} if MODEL else {}), "gov.hmrc.income_tax.rates.uk[0].rate": {"2024-01-01": 0.25}})), 2024, REL)),
        ("couple", lambda: show(home(([{"employment_income": 20000, "gift_aid": 80, "employee_pension_contributions": 500}, {"employment_income": 6000, "gift_aid": 160, "personal_pension_contributions": 250}], {PREV: 30000}, (8,))), 2024, REL)),
        ("payroll giving and trade loss", lambda: show(lone(22000, 30000, payroll_giving=100, trading_loss=1000), 2024, CUR, REL)),
    ])
