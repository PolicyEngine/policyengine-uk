"""Hand calculations for the employee NI deduction in the carer earnings test."""

import pytest

from policyengine_uk import Simulation


def carer(year, country="ENGLAND", **inputs):
    person = {"age": 45, "care_hours": 40, **inputs}
    return Simulation(
        situation={
            "people": {"carer": {k: {year: v} for k, v in person.items()}},
            "benunits": {"family": {"members": ["carer"]}},
            "households": {"home": {"members": ["carer"], "country": {year: country}}},
        }
    )


def test_carer_at_the_limit():
    # Annual director band: (12,258 - 11,908) x 12.73% = 44.555 -> 44.55.
    sim = carer(
        "2022",
        employment_income=12258,
        personal_pension_contributions=10697.86,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance", 2022)[0] == 0
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        132.01 * 52, abs=0.001
    )
    assert sim.calculate("ni_class_1_employee", 2022)[0] == pytest.approx(
        44.555, abs=0.0001
    )


def test_monthly_deduction():
    # (13,462.89 - 241.73 x 52) x 8% / 12 -> 5.95 each month.
    sim = carer(
        "2025", employment_income=13462.89, personal_pension_contributions=6040.72
    )
    assert sim.calculate("carers_allowance", 2025)[0] == 0
    assert sim.calculate("carers_allowance_earnings", 2025)[0] == pytest.approx(
        13462.89 - 178.578 - 12 * 5.95 - 3020.36, abs=0.001
    )


@pytest.mark.parametrize(
    "year,limit,rate,pay,monthly_ni,country",
    [
        # (9,000.40 - 155 x 52) x 12% / 12 = 9.404.
        ("2015", 110, 62.10, 9000.40, 9.40, "ENGLAND"),
        ("2024", 151, 81.90, 13462.89, 5.95, "ENGLAND"),
        ("2026", 204, 86.45, 13462.89, 5.95, "ENGLAND"),
        ("2026", 204, 86.45, 13462.89, 5.95, "SCOTLAND"),
    ],
)
@pytest.mark.parametrize("pence", [-1, 0, 1])
def test_weekly_boundary(year, limit, rate, pay, monthly_ni, country, pence):
    # Net-pay contributions leave no taxable pay above the allowance.
    net = 52 * (limit + pence / 100)
    pension = round(2 * (pay - monthly_ni * 12 - net), 2)
    sim = carer(
        year, country, employment_income=pay, employee_pension_contributions=pension
    )
    benefit = "carer_support_payment" if country == "SCOTLAND" else "carers_allowance"
    assert sim.calculate("carers_allowance_earnings", year)[0] == pytest.approx(
        net, abs=0.001
    )
    assert sim.calculate(benefit, year)[0] == pytest.approx(
        52 * rate if pence <= 0 else 0, abs=0.001
    )


def test_trader():
    sim = carer(
        "2026", self_employment_income=15000, personal_pension_contributions=7700
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        15000 - (15000 - 12570) * 0.26 - 3850, abs=0.001
    )


def test_rounding_up_restores_award():
    # (13,463.50 - 12,569.96) x 8% / 12 = 5.9569... -> 5.96.
    sim = carer(
        "2026", employment_income=13463.50, employee_pension_contributions=5566.96
    )
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        10608.50, abs=0.001
    )
    assert sim.calculate("carers_allowance", 2026)[0] == pytest.approx(
        86.45 * 52, abs=0.001
    )


def test_monthly_halfpenny():
    # (13,463.21 - 12,569.96) x 8% / 12 = 5.955 exactly.
    sim = carer("2026", employment_income=13463.21, employee_pension_contributions=6000)
    assert sim.calculate("carers_allowance_earnings", 2026)[0] == pytest.approx(
        13463.21 - 12 * 5.95 - 3000, abs=0.001
    )


def test_supplied_director_deduction():
    sim = carer(
        "2022",
        employment_income=12258,
        ni_class_1_employee=120,
        is_full_year_category_a_director=True,
    )
    assert sim.calculate("carers_allowance_earnings", 2022)[0] == pytest.approx(
        12258 - 120, abs=0.001
    )
