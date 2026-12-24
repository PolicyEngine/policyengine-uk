"""Throwaway: each person alone and beside the others."""
import numpy as np
import pytest

from policyengine_uk.tests.test_ni_full_year_director_years import (
    DIRECTOR,
    DIRECTOR_EMPLOYER_RATE,
    EMPLOYER_RATE,
    OUTPUTS,
    PENSION_EXEMPTION,
    REFORMS,
    SACRIFICE_CAP,
    SACRIFICER,
    SECONDARY_THRESHOLD,
    UNDER_21,
    drawn_people,
    simulate,
)

MORE = [*OUTPUTS, "salary_sacrifice_pension_ni_employer", "salary_sacrifice_pension_ni_employee", "esa_exempt_work_earnings", "income_tax", "household_net_income"]
C1 = "gov.hmrc.national_insurance.class_1"
CASES = [
    (2022, {EMPLOYER_RATE: np.float64(0.17)}),
    (2022, {DIRECTOR_EMPLOYER_RATE: np.float64(0.13), SACRIFICE_CAP: 1_000}),
    (2022, {SACRIFICE_CAP: 1_000, EMPLOYER_RATE: 0.1505, SECONDARY_THRESHOLD: 200}),
    (2022, {SACRIFICE_CAP: 0, PENSION_EXEMPTION: False, DIRECTOR_EMPLOYER_RATE: 0}),
    (2022, {SACRIFICE_CAP: 1_000, f"{C1}.directors.full_year_category_a_2022_23.in_effect": False}),
    (2023, {SACRIFICE_CAP: 1_000, f"{C1}.employee_scale[1].rate": 0.15}),
    (2023, {SACRIFICE_CAP: 1_000, EMPLOYER_RATE: 0.16, f"{C1}.thresholds.apprentice_upper_secondary_threshold": 300}),
]


@pytest.mark.parametrize("case", range(len(CASES)))
def test_alone(case):
    year, reform = CASES[case]
    people = [DIRECTOR, SACRIFICER, UNDER_21, *drawn_people(100 + case, 15)]
    people = [{**p, "would_claim": 1} if False else p for p in people]
    together = simulate(people, year, reform)
    wrong = []
    for i, person in enumerate(people):
        alone = simulate([person], year, reform)
        for v in MORE:
            a, b = together.calculate(v, year)[i], alone.calculate(v, year)[0]
            if a != b:
                wrong.append((v, float(a), float(b), i))
    assert not wrong, (case, len(wrong), wrong[:4])
