"""Plan 2 borrowers who don't answer the course question: prints rates to compare."""
import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

N = 400


def draw(year):
    r = np.random.default_rng(3696 + year)
    people = {}
    for i in range(N):
        p = dict(age=int(r.integers(23, 60)), student_loan_plan="PLAN_2", student_loan_balance=40_000)
        k = i % 8
        if k != 5:
            p["employment_income"] = float(np.round(r.uniform(15_000, 65_000), 2))
        if k == 1:
            p["savings_interest_income"] = float(np.round(r.uniform(100, 9_000), 2))
        if k == 2:
            p["dividend_income"] = float(np.round(r.uniform(100, 9_000), 2))
        if k == 3:
            p["property_income"] = float(np.round(r.uniform(100, 12_000), 2))
        if k == 4:
            p["payroll_giving"] = float(np.round(r.uniform(100, 3_000), 2))
        if k in (5, 6):
            p["self_employment_income"] = float(np.round(r.uniform(1_500, 60_000), 2))
        if k in (6, 7):
            p["employee_pension_contributions"] = float(np.round(r.uniform(100, 6_000), 2))
        people[f"p{i}"] = p
    return people


def rates(people, year, course=None):
    sit = {"people": {}, "benunits": {}, "households": {}}
    for n, p in people.items():
        q = {k: {year: v} for k, v in p.items()}
        if course is not None:
            q["in_plan_2_course_period"] = {year: course}
        sit["people"][n] = q
        sit["benunits"]["b" + n] = {"members": [n]}
        sit["households"]["h" + n] = {"members": [n]}
    return Simulation(situation=sit).calculate("plan_2_interest_rate", year)


@pytest.mark.parametrize("year", [2015, 2016, 2018, 2020, 2021, 2025, 2026])
def test_draw(year):
    people = draw(year)
    out = [("U", rates(people, year))]
    if "in_plan_2_course_period" in system.variables:
        out += [("N", rates(people, year, 0)), ("Y", rates(people, year, 1))]
    lines = []
    for k, a in out:
        v = [f"{x * 1e7:.0f}" for x in a]
        lines += [f"@@{year} {k} {j} " + " ".join(v[j : j + 40]) for j in range(0, N, 40)]
    assert False, "\n".join(lines)
