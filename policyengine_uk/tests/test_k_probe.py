"""Throwaway."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.scenarios.company_car_tax_rise_2030 import COMPANY_CAR_TAX_RISE_2030
from policyengine_uk.tests.test_employer_ni_class_1a_incidence import EXEMPT_FROM_65, LIABLE_AT_ANY_AGE, values

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
H = 0.9984


def sim(year, people, reform, country="ENGLAND"):
    return Simulation(
        situation={
            "people": {f"p{i}": {k: {year: v} for k, v in p.items()} for i, p in enumerate(people)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(len(people))},
            "households": {f"h{i}": {"members": [f"p{i}"], "country": {year: country}} for i in range(len(people))},
        },
        reform=reform,
    )


PEOPLE = [
    dict(age=68, employment_income=60_000),
    dict(age=40, employment_income=60_000),
    dict(age=68, employment_income=0),
    dict(age=68, employment_income=4_000),
    dict(age=68, employment_income=60_000, employer_pension_contributions=10_000),
    dict(age=68, employment_income=60_000, pension_contributions_via_salary_sacrifice=5_000),
    dict(age=68, employment_income=1),
    dict(age=20, employment_income=60_000),
]


@pytest.mark.parametrize("country", ["ENGLAND", "SCOTLAND"])
@pytest.mark.parametrize("year", [2026, 2030])
def test_mixed(year, country):
    s = sim(year, PEOPLE, EXEMPT_FROM_65, country)
    b = s.baseline
    change = values(s, "employer_ni_fixed_employer_cost_change", year)
    ni_b = values(b, "ni_class_1_employer", year)
    print(year, change, ni_b, values(b, "employer_cost", year), values(s, "employer_cost", year))
    exempt = np.array([p["age"] >= 65 and p["employment_income"] > 0 for p in PEOPLE])
    np.testing.assert_allclose(change, np.where(exempt, ni_b, 0), atol=0.02)
    np.testing.assert_allclose(values(s, "employer_cost", year), values(b, "employer_cost", year), atol=0.05)
    np.testing.assert_allclose(values(s, "baseline_employer_cost", year), values(b, "employer_cost", year), atol=0.05)
    np.testing.assert_allclose(values(s, "adjusted_employer_cost", year), values(s, "employer_cost", year), atol=0.05)


def test_half_incidence():
    half = {"gov.contrib.policyengine.employer_ni.employee_incidence": {"2030-04-06.2100-12-31": 0.5}}
    s = sim(2030, PEOPLE[:2], (EXEMPT_FROM_65, half))
    assert values(s, "employer_ni_fixed_employer_cost_change", 2030) == pytest.approx([4_117.80, 0], abs=0.02)
    left = values(s, "baseline_employer_cost", 2030) - values(s, "adjusted_employer_cost", 2030)
    assert left == pytest.approx([4_117.80, 0], abs=0.02)


def test_mirror_with_rate_rise():
    rate = {"gov.hmrc.national_insurance.class_1.employer_scale[1].rate": {"2030-04-06.2100-12-31": 0.16}}
    people = [dict(age=15, employment_income=60_000), dict(age=68, employment_income=60_000), dict(age=40, employment_income=60_000)]
    s = sim(2030, people, (LIABLE_AT_ANY_AGE, rate))
    pay = 60_000 * H
    k = pay + 0.15 * (pay - 5_000)
    want = [(pay + 0.16 * 50_270) / 1.16 - pay, (k + 0.16 * 5_000) / 1.16 - pay, (k + 0.16 * 5_000) / 1.16 - pay]
    assert values(s, "employer_ni_fixed_employer_cost_change", 2030) == pytest.approx(want, abs=0.02)


@pytest.mark.parametrize("reform", [EXEMPT_FROM_65, COMPANY_CAR_TAX_RISE_2030])
def test_report_household(reform):
    p = dict(age=68, employment_income=60_000, company_car_list_price=50_000, company_car_co2_emissions=0)
    s = sim(2030, [p], reform)
    print("REPORT", values(s, "employment_income", 2030), values(s, "baseline_employer_cost", 2030), values(s, "employer_cost", 2030))
    want = 68_139.60 if reform is EXEMPT_FROM_65 else 59_904 - 75 / 1.15
    assert values(s, "employment_income", 2030) == pytest.approx([want], abs=0.02)
