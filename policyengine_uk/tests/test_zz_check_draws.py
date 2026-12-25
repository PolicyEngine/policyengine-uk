"""Throwaway: drawn households, main against the fixes for 3553 and 3554."""

import hashlib
from collections import Counter

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.utils import student_loans as mod

FIXED = hasattr(mod, "UNEARNED_INCOME")
HAS_CARE = "maintenance_loan_care_leaver" in system.variables
REGIONS = ("NORTH_WEST", "LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
ALL = (2015, 2016, 2018, 2020, 2021, 2023, 2024, 2025, 2026, 2027, 2030)
YEARS = [(2015, 2016)]
PLANS = ("NONE", "PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE")
LIM = (0, 0, 0, 1, 500, 1000, 1000.01, 1999.99, 2000, 2000.01, 2001, 2500, 5000, -700)
MONEY = {
    "employment_income": (0, 12_000, 21_000, 25_000, 27_295, 29_385, 31_111.11, 60_000, 130_000),
    "self_employment_income": (0, 0, 0, 900, 8_000, 30_000, -4_000),
    "trading_loss": (0, 0, 0, 0, 3_000, 40_000),
    "dividend_income": LIM,
    "savings_interest_income": LIM,
    "other_investment_income": (0, 0, 0, 300, -100),
    "property_income": LIM,
    "miscellaneous_income": LIM,
    "jsa_contrib_reported": (0, 0, 0, 0, 400, 2_000, 4_000),
    "esa_contrib_reported": (0, 0, 0, 0, 3_000, 9_000),
    "incapacity_benefit_reported": (0, 0, 0, 0, 0, 2_000),
    "state_pension": (0, 0, 0, 9_000),
    "private_pension_income": (0, 0, 0, 1_500, 15_000),
    "carers_allowance": (0, 0, 0, 3_000),
    "benefits_in_kind": (0, 0, 0, 2_500),
    "payroll_giving": (0, 0, 0, 600),
    "personal_pension_contributions": (0, 0, 0, 2_000),
    "gift_aid": (0, 0, 0, 500),
    "student_loan_balance": (0, 0, 0, 50, 20_000),
}


def build(homes, year, **options):
    people, benunits, households = {}, {}, {}
    for h, (region, families) in enumerate(homes):
        members = []
        for b, family in enumerate(families):
            names = [f"p{h}_{b}_{n}" for n in range(len(family))]
            for name, inputs in zip(names, family):
                people[name] = {k: {year: v} for k, v in inputs.items()}
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    s = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=s, **options)


def adult(rng, unearned=True):
    skip = () if unearned else (
        "dividend_income", "savings_interest_income", "other_investment_income",
        "property_income", "miscellaneous_income", "jsa_contrib_reported",
        "esa_contrib_reported", "incapacity_benefit_reported",
    )
    out = {k: (0 if k in skip else float(rng.choice(v))) for k, v in MONEY.items()}
    out["age"] = int(rng.integers(19, 80))
    out["student_loan_plan"] = str(rng.choice(PLANS))
    return out


def child(rng):
    zero = {k: 0 for k in MONEY}
    return {**zero, "age": int(rng.integers(0, 16)), "student_loan_plan": "NONE"}


def homes(year, seed, n=150, unearned=True):
    rng = np.random.default_rng([year, seed])
    out = []
    for _ in range(n):
        families = []
        for _ in range(int(rng.integers(1, 4))):
            family = [adult(rng, unearned) for _ in range(int(rng.integers(1, 3)))]
            family += [child(rng) for _ in range(int(rng.integers(0, 3)))]
            families.append(family)
        out.append((str(rng.choice(REGIONS)), families))
    return out


def d(sim, name, year):
    return np.asarray(sim.calculate(name, year), dtype=np.float64)


def parts(sim, year):
    pence = lambda name: np.rint(d(sim, name, year) * 100)
    donation = pence("payroll_giving")
    kind = np.minimum(pence("taxable_employment_income") + donation, pence("benefits_in_kind"))
    base = pence("net_income") + donation - kind
    # raw inputs, each source worked out here
    rent = np.maximum(0, pence("property_income") - pence("property_allowance_deduction")
                      - pence("deductible_property_finance_costs"))
    interest = np.maximum(0, pence("savings_interest_income") + pence("other_investment_income"))
    dividends = np.maximum(0, pence("dividend_income"))
    other = np.maximum(0, pence("miscellaneous_income")) - pence("miscellaneous_income_trading_allowance_deduction")
    unearned = rent + interest + dividends + other + pence("jsa_contrib_reported")
    never = pence("esa_contrib_reported") + pence("incapacity_benefit_reported")
    main = np.maximum(0, base) / 100
    law = np.maximum(0, base - never - np.where(unearned > 200_000, 0, unearned)) / 100
    return main, law, unearned / 100, never / 100


def repay(sim, year, income):
    p = system.parameters.gov.hmrc.student_loans
    at = f"{year}-06-01"
    plan = np.asarray(sim.calculate("student_loan_plan", year)).astype(str)
    out = np.zeros(len(income))
    for name in PLANS[1:]:
        t = getattr(p.thresholds, name.lower())(at)
        rate = 0.06 if name == "POSTGRADUATE" else 0.09
        if name == "PLAN_5" and year < 2026:
            continue
        mask = plan == name
        out[mask] = rate * np.maximum(0, income[mask] - t)
    balance = d(sim, "student_loan_balance", year)
    return np.where(balance > 0, np.minimum(out, balance), out), plan


def look_repayments(year):
    sim = build(homes(year, 1), year)
    got = d(sim, "student_loan_repayment", year)
    main, law, unearned, never = parts(sim, year)
    was, plan = repay(sim, year, main)
    now, _ = repay(sim, year, law)
    want = now if FIXED else was
    worst = np.abs(got - want).max()
    change = now - was
    kinds = Counter()
    for c, u, n in zip(change, unearned, never):
        if abs(c) > 0.004:
            kinds[("less" if c < 0 else "MORE", "small unearned" if 0 < u <= 2000 else "over 2000" if u > 2000 else "none", "esa/ib" if n > 0 else "-")] += 1
    only_unearned = never == 0
    text = (f"RESULT repay {year} fixed={FIXED} n={len(got)} borrowers={(plan != 'NONE').sum()} worst={worst:.4f} "
            f"changed={(np.abs(change) > .004).sum()} most_less_unearned_only={change[only_unearned].min():.2f} most_less={change.min():.2f} most_more={change.max():.4f} {dict(kinds)}")
    return text


def look_digests(year):
    """The same on main and with the fixes, where neither rule can apply."""
    sim = build(homes(year, 2, n=60, unearned=False), year)
    h = hashlib.sha256()
    for name in ("student_loan_repayment", "plan_2_interest_rate", "student_loan_interest_rate",
                 "maintenance_loan", "maintenance_loan_household_income", "travel_grant",
                 "hbai_household_net_income", "household_net_income", "income_tax", "gov_balance"):
        h.update(np.asarray(sim.calculate(name, year)).tobytes())
    sim = build(student_homes(year), year)
    k = hashlib.sha256()
    for name in SUPPORT + ("maintenance_loan_household_income", "hbai_household_net_income", "gov_balance"):
        k.update(np.asarray(sim.calculate(name, year)).tobytes())
    return f"RESULT digest {year} fixed={FIXED} {h.hexdigest()[:16]} students {k.hexdigest()[:16]}"


def look_net(year):
    sims = [build(student_homes(year, care), year) for care in (False, True)]
    names = ("travel_grant", "hbai_household_net_income", "household_net_income", "gov_balance")
    diff = {}
    for n in names:
        x = d(sims[1], n, year) - d(sims[0], n, year)
        diff[n] = [int((x > .01).sum()), int((x < -.01).sum()), float(x.sum().round(2))]
    return f"RESULT net {year} {diff}"


def look_interest(year):
    """Every rate against main's rule on the lawful income: does any rate rise?"""
    pay = [float(x) for x in np.arange(18_000, 62_000, 400)] + [29_385.0, 27_295.0, 51_245.0]
    rows = []
    for amount in pay:
        for extra in ({}, {"dividend_income": 2_000.0}, {"savings_interest_income": 900.0},
                      {"dividend_income": 2_000.01}, {"esa_contrib_reported": 5_000.0}):
            row = {"age": 30, "student_loan_plan": "PLAN_2", "employment_income": amount,
                   "dividend_income": 0.0, "savings_interest_income": 0.0, "esa_contrib_reported": 0.0}
            rows.append({**row, **extra})
    sim = build([("NORTH_WEST", [[r]]) for r in rows], year)
    got = d(sim, "plan_2_interest_rate", year)
    base = got[0::5]
    # what main gives: the rate for the whole income, as pay only
    totals = [{**r, "employment_income": sum(r[k] for k in ("employment_income", "dividend_income", "savings_interest_income", "esa_contrib_reported")),
               "dividend_income": 0.0, "savings_interest_income": 0.0, "esa_contrib_reported": 0.0} for r in rows]
    whole = d(build([("NORTH_WEST", [[r]]) for r in totals], year), "plan_2_interest_rate", year)
    diff = got - whole
    per = [f"{diff[i::5].min():+.6f}/{diff[i::5].max():+.6f}" for i in range(5)]
    same = [bool(np.array_equal(got[i::5], base)) for i in (1, 2, 4)]
    return f"RESULT interest {year} fixed={FIXED} (pay,div2000,int900,div2000.01,esa5000) less/more than whole income {per} equal to pay only {same}"


SUPPORT = ("maintenance_loan", "travel_grant", "adult_dependants_grant", "childcare_grant", "parents_learning_allowance")


def student_homes(year, care=None, n=120, income=None):
    rng = np.random.default_rng([year, 9])
    out = []
    for h in range(n):
        base = {"age": 40, "employment_income": 0.0, "in_HE": False, "dividend_income": 0.0,
                "travel_grant_eligible_expenses": 0.0, "childcare_expenses": 0.0,
                "travel_grant_clinical_placement": False}
        def person(age, pay, he=False, **more):
            row = {**base, "age": age, "employment_income": float(pay), "in_HE": he, **more}
            if care is not None:
                row["maintenance_loan_care_leaver"] = bool(care and he)
            return row
        pays = (0, 10_000, 25_000, 25_007, 42_875, 60_000, 150_000)
        families = [[person(int(rng.integers(45, 60)), rng.choice(pays))]]
        if rng.random() < 0.5:
            families[0].append(person(int(rng.integers(45, 60)), rng.choice(pays)))
        kind = int(rng.integers(0, 6))
        s = lambda: person(int(rng.choice((17, 18, 19, 22, 24, 25, 30, 59, 60, 70))), rng.choice((0, 3_000, 30_000, 80_000)), True,
                           travel_grant_eligible_expenses=float(rng.choice((0, 400, 1_500))),
                           travel_grant_clinical_placement=bool(rng.random() < 0.7))
        if kind == 0:
            families = [[s()]]
        elif kind == 1:
            families.append([s()])
        elif kind == 2:
            families.append([s(), person(int(rng.integers(20, 40)), rng.choice(pays))])
        elif kind == 3:
            families.append([s(), person(3, 0, childcare_expenses=float(rng.choice((0, 9_000))))])
        elif kind == 4:
            families += [[s()], [s()]]
        else:
            families.append([s()])
            families.append([person(35, rng.choice(pays))])
        out.append((str(rng.choice(REGIONS)), families))
    return out


def look_care(year):
    off, on = (build(student_homes(year, care), year) for care in (False, True))
    none = build(student_homes(year), year)
    he = d(on, "maintenance_loan_care_leaver", year) > 0
    notes = {}
    for name in SUPPORT + ("maintenance_loan_household_income", "hbai_household_net_income", "household_net_income"):
        a, b, c = d(off, name, year), d(on, name, year), d(none, name, year)
        assert np.array_equal(a, c), name
        diff = b - a
        notes[name] = (int((diff > 0.004).sum()), int((diff < -0.004).sum()), round(diff.max(), 2), round(diff.min(), 2))
    # Independent oracle for the loan.
    place = np.asarray(on.calculate("maintenance_loan_living_arrangement", year)).astype(str)
    support = d(on, "maintenance_loan_entitled_to_benefits", year) > 0
    age = d(on, "age", year)
    eligible = d(on, "maintenance_loan_eligible", year) > 0
    loan = d(on, "maintenance_loan", year)
    others = np.array_equal(loan[~he], d(off, "maintenance_loan", year)[~he])
    if year == 2026:
        X = {"LIVING_WITH_PARENTS": (9_118, 10_757), "AWAY_IN_LONDON": (14_135, 15_415), "AWAY_OUTSIDE_LONDON": (10_830, 12_345)}
        want = np.array([0 if not e else 4_582 if a >= 60 else X[p][int(s)] for e, a, p, s in zip(eligible, age, place, support)])
    else:
        own = d(on, "net_income", year)
        fam = np.asarray(on.map_result(on.map_result(own, "person", "benunit"), "benunit", "person"), dtype=float) if hasattr(on, "map_result") else None
        homes_ = student_homes(year, False)
        i = 0
        for _, families in homes_:
            for family in families:
                for row in family:
                    row["maintenance_loan_household_income"] = 0.0 if year > 2026 and he[i] else float(fam[i])
                    i += 1
        want = d(build(homes_, year), "maintenance_loan", year)
    wrong = int((loan[he] != want[he]).sum())
    return f"RESULT care {year} students={int(he.sum())} eligible={int(eligible.sum())} wrong={wrong} others_same={others} up/down/most/least {notes}"


@pytest.mark.parametrize("years", YEARS)
@pytest.mark.parametrize("look", [look_repayments, look_digests, look_interest] + [look_net] * HAS_CARE)
def test_looks(look, years):
    out = []
    years = (2018, 2024, 2026, 2027) if look.__name__ == "look_net" else years
    for year in years:
        try:
            out.append(look(year))
        except Exception as e:  # noqa: BLE001
            out.append(f"RESULT ERROR {look.__name__} {year} {type(e).__name__} {str(e)[:300]}")
    pytest.fail("\n".join(out), pytrace=False)


def test_odd_cases():
    out = []
    # model years before 2016, and before 2015
    for year in (2014, 2015):
        for name in ("student_loan_repayment", "maintenance_loan", "plan_2_interest_rate"):
            row = {"age": 20, "employment_income": 40_000.0, "dividend_income": 1_500.0, "in_HE": True, "student_loan_plan": "PLAN_1"}
            try:
                out.append((year, name, d(build([("NORTH_WEST", [[row]])], year), name, year).tolist()))
            except Exception as e:  # noqa: BLE001
                out.append((year, name, type(e).__name__, str(e)[:80]))
    if HAS_CARE:
        # the parents in the student's own family, and foster carers in another
        for families in ([[{"age": 50}, {"age": 19, "in_HE": True}]], [[{"age": 50}], [{"age": 19, "in_HE": True}]]):
            for f in families:
                for p in f:
                    p.setdefault("in_HE", False)
                    p["employment_income"] = 60_000.0 if p["age"] == 50 else 0.0
                    p["maintenance_loan_care_leaver"] = p["age"] == 19
            for year in (2025, 2026):
                sim = build([("NORTH_WEST", families)], year)
                out.append((year, "own family" if len(families) == 1 else "other family",
                            d(sim, "maintenance_loan_household_income", year).tolist(), d(sim, "maintenance_loan", year).tolist()))
        sim = Simulation(situation={"people": {"a": {"age": {2025: 20}, "in_HE": {2025: True}, "employment_income": {2025: 60_000}, "maintenance_loan_care_leaver": {2025: True}}},
                                    "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {2025: "NORTH_WEST"}}}})
        out.append(("input for 2025 only, read in 2026", d(sim, "maintenance_loan_care_leaver", 2026).tolist(), d(sim, "maintenance_loan", 2026).tolist()))
    # supplied totals
    for extra in ({"net_income": 30_000.0}, {"adjusted_net_income": 30_000.0}, {"taxable_social_security_income": 1_000.0, "employment_income": 30_000.0}):
        row = {"age": 30, "student_loan_plan": "PLAN_2", "dividend_income": 1_500.0, "esa_contrib_reported": 0.0, **extra}
        sim = build([("WALES", [[row]])], 2026)
        out.append((list(extra), d(sim, "student_loan_repayment", 2026).tolist(), d(sim, "plan_2_interest_rate", 2026).tolist()))
    # RPI of 7% by reform: the 6% cap covers only those over the threshold
    pytest.fail("\n".join(f"RESULT odd {o}" for o in out), pytrace=False)
