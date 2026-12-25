"""Throwaway: the checker's households."""
import numpy as np
import pytest

from policyengine_uk import Simulation

C1 = "gov.hmrc.national_insurance.class_1"
RATE = f"{C1}.employer_scale[1].rate"
THR = f"{C1}.employer_scale[1].threshold"
UST = f"{C1}.thresholds.upper_secondary_threshold"
AUST = f"{C1}.thresholds.apprentice_upper_secondary_threshold"
AGE21 = f"{C1}.secondary_zero_rate_age_limits.under_21_group"
CAP = "gov.hmrc.national_insurance.salary_sacrifice_pension_cap"
EXEMPT = "gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions"
SHARE = "gov.contrib.policyengine.employer_ni.employee_incidence"
DIR = f"{C1}.directors.full_year_category_a_2022_23.employer_rate"
ON = f"{C1}.directors.full_year_category_a_2022_23.in_effect"
D = "is_full_year_category_a_director"


def sim(people, year, reform=None, together=False, household=None, benunit=None):
    n = range(len(people))
    names = [f"p{i}" for i in n]
    groups = [names] if together else [[x] for x in names]
    return Simulation(
        situation={
            "people": {
                f"p{i}": {k: {year: v} for k, v in p.items()}
                for i, p in enumerate(people)
            },
            "benunits": {
                f"b{i}": {"members": g, **{k: {year: v} for k, v in (benunit or {}).items()}}
                for i, g in enumerate(groups)
            },
            "households": {
                f"h{i}": {"members": g, **{k: {year: v} for k, v in (household or {}).items()}}
                for i, g in enumerate(groups)
            },
        },
        reform=reform
        and {k: {f"{year}-01-01.2100-12-31": v} for k, v in reform.items()},
    )


def show(name, s, year, variables):
    return f"\nSHOW {name}: " + "; ".join(
        f"{v}={np.round(np.asarray(s.calculate(v, year), dtype=float), 3).tolist()}"
        for v in variables
    )


def test_show():
    out = ""
    base = {"age": 40, "employment_income": 30_000.0, "pension_contributions_via_salary_sacrifice": 6_000.0}
    emp, dire, young = base, {**base, D: True}, {**base, "age": 20}
    pay = ["employment_income", "adjusted_employer_cost", "baseline_employer_cost"]
    try:
        for name, people, reform in [
            ("cap, employee", [emp], {CAP: 2_000}),
            ("cap+dir16, employee alone", [emp], {CAP: 2_000, DIR: 0.16}),
            ("cap+dir16, director+employee", [dire, emp], {CAP: 2_000, DIR: 0.16}),
            ("cap+ord16, director alone", [dire], {CAP: 2_000, RATE: 0.16}),
            ("cap+ord16, director+employee", [dire, emp], {CAP: 2_000, RATE: 0.16}),
            ("cap+ust500, employee+20", [emp, young], {CAP: 2_000, UST: 500}),
            ("ord18 250k", [{"age": 40, "employment_income": 250_000.0}], {RATE: 0.18}),
        ]:
            if not any(D in p for p in people) and DIR not in reform:
                out += show(name, sim(people, 2022, reform), 2022, pay)
    except Exception as e:
        out += f"\nSHOW error {type(e).__name__} {str(e)[:300]}"
    try:
        s = sim(
            [{"age": 40, "employment_income": 30_000.0, D: d, "uc_minimum_income_floor_gross": 30_000.0} for d in (True, False)],
            2023,
        )
        v = ["ni_class_1_employee", "uc_minimum_income_floor_national_insurance"]
        out += show("mif", s, 2023, v)
        m = "gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance"
        for r in (0.12, 0.2):
            s = sim(
                [{"age": 40, "employment_income": 30_000.0, D: d, "uc_minimum_income_floor_gross": 30_000.0} for d in (True, False)],
                2023, {m: False, f"{C1}.employee_scale[1].rate": r},
            )
            out += show(f"mif class 1 {r}", s, 2023, v)
    except Exception as e:
        out += f"\nSHOW error {type(e).__name__} {str(e)[:300]}"
    for d in (True, False):
        try:
            s = sim(
                [{"age": 40, "employment_income": 30_000.0, D: d}, {"age": 5}, {"age": 8}],
                2023, None, True, {"region": "LONDON", "rent": 15_000.0, "tenure_type": "RENT_FROM_COUNCIL"},
            )
            out += show(f"uc {d}", s, 2023, ["universal_credit", "ni_class_1_employee", "household_net_income"])
            s = sim(
                [{"age": 40, "employment_income": 14_000.0, "hours_worked": 1040.0, D: d}],
                2023, None, True,
                {"region": "SCOTLAND", "rent": 7_000.0, "tenure_type": "RENT_FROM_COUNCIL", "council_tax": 1_200.0},
                {"would_claim_uc": False, "housing_benefit_reported": 100.0},
            )
            out += show(f"hb {d}", s, 2023, ["housing_benefit", "council_tax_benefit", "ni_class_1_employee"])
        except Exception as e:
            out += f"\nSHOW error {type(e).__name__} {str(e)[:300]}"
    raise AssertionError(out)


def schedule(p, r):
    d = p[D]
    ordinary = r.get(RATE, 0.1505)
    rate = (r.get(DIR, 0.1453) if r.get(ON, True) else ordinary) if d else ordinary
    weekly = r.get(THR, 175)
    if p["age"] < r.get(AGE21, 21):
        weekly = max(weekly, r.get(UST, 966.73))
    if p["is_apprentice"] and p["age"] < 25:
        weekly = max(weekly, r.get(AUST, 966.73))
    return rate, weekly * 52, r.get(EXEMPT, True)


CASES = [
    {CAP: 0, DIR: 0.10},
    {CAP: 500, RATE: 0.0},
    {CAP: 500, DIR: 0.0, UST: 200},
    {CAP: 1_000, AGE21: 25},
    {CAP: 1_000, AUST: 300},
    {CAP: 1_000, ON: False},
    {CAP: 1_000, ON: False, RATE: 0.1453},
    {CAP: 1_000, THR: 966.73},
    {CAP: 1_000, THR: 0, DIR: 0.2, SHARE: 0.4},
    {CAP: 1_000, RATE: 0.1505, DIR: 0.1453, THR: 175, UST: 966.73},
    {CAP: 1_000, EXEMPT: False, RATE: 0.3, AUST: 1_200},
    {DIR: 0.138, RATE: 0.138, THR: 96},
]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_reference(case):
    r = CASES[case]
    rng = np.random.default_rng(900 + case)
    people = []
    for i in range(250):
        pay = float(rng.choice([0, 0.01, 9_100, 9_100.01, 50_269.96, 50_270, rng.uniform(0, 14_000), rng.uniform(0, 70_000), rng.uniform(0, 400_000)]))
        people.append({
            "age": int(rng.choice([17, 20, 21, 24, 25, 40, 64])),
            "is_apprentice": bool(rng.random() < 0.3),
            D: bool(rng.random() < 0.5),
            "employment_income": round(pay, 2),
            "pension_contributions_via_salary_sacrifice": round(float(rng.choice([0, 500, 1_000, rng.uniform(0, 9_000)])), 2),
            "employer_pension_contributions": round(float(rng.choice([0, rng.uniform(0, 9_000)])), 2),
            "statutory_sick_pay": round(float(rng.choice([0, 0, rng.uniform(0, 2_000)])), 2),
        })
    expected = []
    for p in people:
        pay, pen, ssp = p["employment_income"], p["employer_pension_contributions"], p["statutory_sick_pay"]
        a, b = schedule(p, {}), schedule(p, r)
        capped = pay * (1 - 0.0016) if CAP in r else pay
        if a == b:
            expected.append(capped)
            continue
        cost = pay + a[0] * max(pay + ssp - a[1], 0)
        excess = max(p["pension_contributions_via_salary_sacrifice"] - r[CAP], 0) if CAP in r else 0
        # charge on new pay
        fixed = ssp + excess + (0 if b[2] else pen) - b[1]
        new = cost if cost + fixed <= 0 else (cost - b[0] * fixed) / (1 + b[0])
        change = (max(new, 0) - capped) * r.get(SHARE, 1) if capped > 0 else 0
        expected.append(capped + change)
    s = sim(people, 2022, r)
    got = np.asarray(s.calculate("employment_income", 2022), dtype=float)
    expected = np.array(expected)
    bad = np.flatnonzero(np.abs(got - expected) > 0.005 + 3e-7 * np.abs(expected) + 0.02)
    assert not len(bad), (len(bad), [(people[i], got[i], expected[i]) for i in bad[:3]])
    # Each group alone, to the last bit.
    for keep in (lambda p: p[D], lambda p: not p[D] and p["age"] >= 25):
        rows = [i for i, p in enumerate(people) if keep(p)]
        alone = sim([people[i] for i in rows], 2022, r)
        for v in ("employment_income", "ni_class_1_employer", "adjusted_employer_cost", "salary_sacrifice_pension_ni_employer", "household_net_income", "ni_class_1_employee"):
            np.testing.assert_array_equal(s.calculate(v, 2022)[rows], alone.calculate(v, 2022))
