"""Throwaway household checks."""

import numpy as np
import pytest

from policyengine_uk import Simulation

INCOME = "tax_credits_current_year_income"
CTC = "meets_child_tax_credit_criteria_for_targeted_childcare_entitlement"
WTC = "meets_working_tax_credit_criteria_for_targeted_childcare_entitlement"


def many(cases, year, benunit=None):
    s = dict(people={}, benunits={}, households={})
    for i, people in enumerate(cases):
        names = [f"p{i}_{k}" for k in range(len(people))]
        for n, p in zip(names, people):
            s["people"][n] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{i}"] = {
            "members": names,
            **{k: {year: v} for k, v in (benunit or {}).items()},
        }
        s["households"][f"h{i}"] = {"members": names}
    return Simulation(situation=s)


@pytest.mark.parametrize("year,award,criterion", [(2024, "child_tax_credit", CTC), (2017, "working_tax_credit", WTC)])
def test_limit_sweep(year, award, criterion):
    rng = np.random.default_rng(year)
    limit = 1_619_000
    cases, expected = [], []
    for i in range(900):
        employee = int(rng.integers(0, 2_000_000))
        personal = int(rng.integers(0, 2_000_000))
        gift = int(rng.integers(0, 20_000)) * 4
        sick = int(rng.integers(0, 300_000))
        invest = int(rng.integers(30_000, 300_000))
        off = [-1, 0, 1][i % 3]
        pay = limit + off + employee + personal + gift * 5 // 4 - sick - invest + 30_000
        cases.append([
            {
                "age": 40,
                "employment_income": pay / 100,
                "employee_pension_contributions_reported": employee / 100,
                "personal_pension_contributions": personal / 100,
                "gift_aid": gift / 100,
                "statutory_sick_pay": sick / 100,
                "other_investment_income": invest / 100,
            }
        ])
        expected.append(off <= 0)
    sim = many(cases, year, {award: 1})
    got = np.asarray(sim.calculate(criterion, year), dtype=bool)
    income = np.asarray(sim.calculate(INCOME, year), dtype=float)
    wrong = np.flatnonzero(got != np.array(expected))
    assert not len(wrong), f"PROBE {len(wrong)} wrong " + str([(cases[i], income[i]) for i in wrong[:4]])


def test_figures():
    base = {"age": 60, "weekly_hours": 16, "employment_income": 10_000, "working_tax_credit_reported": 1}
    cases = {
        "plain": base,
        "invest": {**base, "other_investment_income": 1_000},
        "pension": {**base, "personal_pension_contributions": 1_000},
        "gift": {**base, "employment_income": 13_000, "gift_aid": 80},
        "ssp": {**base, "statutory_sick_pay": 1_000},
        "ssp_pension": {**base, "statutory_sick_pay": 1_000, "personal_pension_contributions": 1_000},
        "smp": {**base, "statutory_maternity_pay": 1_000},
        "all": {**base, "employment_income": 20_000, "payroll_giving": 700, "other_investment_income": 800, "employee_pension_contributions_reported": 400, "personal_pension_contributions": 600, "gift_aid": 80},
        "negative_ssp": {**base, "statutory_sick_pay": -100},
        "nil": {**base, "employment_income": 1_000, "personal_pension_contributions": 2_000},
        "report_a": {"age": 40, "weekly_hours": 12, "employment_income": 34_190.06, "personal_pension_contributions": 9_000.06, "employee_pension_contributions_reported": 9_000},
    }
    lines = []
    for year in (2024, 2017, 2012):
        sim = many([[c] for c in cases.values()], year, {"would_claim_uc": False})
        inc = sim.calculate(INCOME, year)
        wtc = sim.calculate("working_tax_credit", year)
        lines.append(f"{year} " + " | ".join(f"{k} {i:.4f} {w:.2f}" for k, i, w in zip(cases, inc, wtc)))
    # The report's parent of a two-year-old, for the childcare criterion.
    for pay, ssp, pen in ((16_500, 500, 500), (16_190, 0, 0), (34_190.06, 0, None)):
        year = 2024
        a = {"age": 40, "weekly_hours": 12, "employment_income": pay, "child_tax_credit_reported": 1, "statutory_sick_pay": ssp}
        a.update({"personal_pension_contributions": pen} if pen is not None else {"personal_pension_contributions": 9_000.06, "employee_pension_contributions_reported": 9_000})
        sim = many([[a, {"age": 2}]], year, {"would_claim_uc": False})
        lines.append(f"parent {pay} {ssp} {pen}: " + " ".join(f"{v}={float(sim.calculate(v, year)[0]):.4f}" for v in (INCOME, "child_tax_credit", "working_tax_credit", CTC, "meets_tax_credit_criteria_for_targeted_childcare_entitlement")))
    sim = many([[{"age": 40, "employment_income": 50_000}]], 2024, {"child_tax_credit": 1})
    raise AssertionError("PROBE " + "\nPROBE ".join(lines))
