"""Throwaway: a digest of the results for people who are not directors."""
import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

C1 = "gov.hmrc.national_insurance.class_1"
RATE = f"{C1}.employer_scale[1].rate"
THRESHOLD = f"{C1}.employer_scale[1].threshold"
CAP = "gov.hmrc.national_insurance.salary_sacrifice_pension_cap"
EXEMPT = "gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions"
VARS = [
    "ni_class_1_employee",
    "ni_class_1_employee_primary",
    "ni_class_1_employee_additional",
    "ni_class_1_employer",
    "salary_sacrifice_pension_ni_employee",
    "salary_sacrifice_pension_ni_employer",
    "baseline_employer_cost",
    "adjusted_employer_cost",
    "employer_cost",
    "employer_ni_fixed_employer_cost_change",
    "employment_income",
    "esa_exempt_work_earnings",
    "ni_class_4",
    "income_tax",
]
ANY_AGE = [
    ("none", {}),
    ("18%", {RATE: 0.18}),
    ("np 17.3%", {RATE: np.float64(0.173)}),
    ("zero", {RATE: 0}),
    ("same", {RATE: np.float64(0.1505)}),
    ("employee", {f"{C1}.employee_scale[1].rate": 0.2}),
    ("cap", {CAP: 2_000}),
    ("cap 18%", {CAP: 2_000, RATE: 0.18}),
    ("cap exempt", {CAP: 2_000, EXEMPT: True}),
]
ADULTS = [
    ("threshold", {THRESHOLD: 100}),
    ("cap threshold", {CAP: 2_000, THRESHOLD: 100.5}),
]


def situation(year, ages, n=160):
    rng = np.random.default_rng(year + len(ages))
    sit = {"people": {}, "benunits": {}, "households": {}}
    for i in range(n):
        p = f"p{i}"
        pay = float(
            np.round(rng.choice([rng.uniform(0, 20_000), rng.uniform(0, 300_000)]), 2)
        )
        person = {
            "age": {year: int(rng.choice(ages))},
            "is_apprentice": {year: bool(rng.random() < 0.3)},
            "employment_income": {year: pay},
            "pension_contributions_via_salary_sacrifice": {
                year: float(np.round(rng.choice([0, rng.uniform(0, 9_000)]), 2))
            },
            "employer_pension_contributions": {
                year: float(np.round(rng.choice([0, rng.uniform(0, 9_000)]), 2))
            },
            "statutory_sick_pay": {
                year: float(np.round(rng.choice([0, rng.uniform(0, 2_000)]), 2))
            },
            "self_employment_income": {
                year: float(np.round(rng.choice([0, 0, rng.uniform(0, 60_000)]), 2))
            },
        }
        # Outside the two years a director is treated as everyone else.
        person["is_full_year_category_a_director"] = {
            year: bool(year not in (2022, 2023) and i % 2)
        }
        sit["people"][p] = person
        sit["benunits"][f"b{i}"] = {"members": [p]}
        sit["households"][f"h{i}"] = {"members": [p]}
    return sit


@pytest.mark.parametrize("year", [2016, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2030])
def test_dump(year):
    digests = {v: hashlib.sha256() for v in VARS}
    per = []
    for ages, reforms in [
        ([15, 17, 18, 20, 21, 24, 30, 45, 64, 70], ANY_AGE),
        ([25, 30, 45, 64], ADULTS),
    ]:
        sit = situation(year, ages)
        for name, reform in reforms:
            sim = Simulation(
                situation=sit,
                reform={
                    k: {f"{year}-01-01.{year + 1}-12-31": x} for k, x in reform.items()
                }
                or None,
            )
            one = hashlib.sha256()
            for v in VARS:
                x = np.asarray(sim.calculate(v, year))
                x = np.where(x == 0, 0, x).astype(x.dtype)
                digests[v].update(x.tobytes())
                one.update(x.tobytes())
            per.append(one.hexdigest()[:5])
    raise AssertionError(
        f"DUMP {year} "
        + " ".join(d.hexdigest()[:5] for d in digests.values())
        + " | "
        + " ".join(per)
    )
