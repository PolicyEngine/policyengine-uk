"""Weekly decisions under ESA regulations 3 and 45 and carer regulation 5."""

import numpy as np
import pytest

from policyengine_uk.tests.test_esa_permitted_work_exact_limit import (
    WORKING,
    simulate,
    worker,
)


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def review_home(year, pay, pension, *, carer=False, partner=None, **other):
    person = dict(
        age=35,
        employment_income=pay,
        employee_pension_contributions=pension,
        hours_worked=780,
        esa_income_reported=0 if carer else 4800,
        care_hours=40 if carer else 0,
    )
    person.update(other)
    members = [person, partner] if partner else [person]
    return simulate(year, [(members, {"would_claim_uc": False}, {})])


def test_monthly_pension():
    # (1200 - 12.16 - 392.65) * 12 / 52 = 183.5054.
    sim = review_home(2024, 14400, 9423.60)
    assert sim.calculate("esa_income", 2024)[0] == 4800


@pytest.mark.parametrize(
    "year,pay,pension,director,net,award",
    [
        # No NI at £1048. Deduct half the pension.
        (2025, 12576, 4819.20, False, 10166.4000, 4800),
        # Annual NI of £60.00 and £0.00 under regs 11 and 12.
        (2020, 10000.04, 5323.91, True, 7278.0850, 4800),
        (2024, 12570.03, 6056.04, True, 9542.0100, 4800),
    ],
)
def test_net_pay(year, pay, pension, director, net, award):
    sim = review_home(year, pay, pension, is_full_year_category_a_director=director)
    assert sim.calculate("esa_exempt_work_earnings", year)[0] == pytest.approx(
        net / 52, abs=0.00001
    )
    assert sim.calculate("esa_income", year)[0] == award


def test_monthly_upper_limit():
    # £303.65 per month leaves £5720.36 after tax, pensions and care.
    sim = review_home(
        2015,
        42600,
        300,
        age=40,
        carer=True,
        is_in_contracted_out_pension_scheme=True,
        personal_pension_contributions=42300,
        carers_allowance_care_charges=5595.84,
    )
    assert sim.calculate("carers_allowance", 2015)[0] == pytest.approx(
        3229.2000, abs=0.001
    )


def test_above_upper_limit():
    # £4167 rather than £4168.67 ends the main band. Net exceeds £140.01.
    sim = review_home(2020, 50040, 600, personal_pension_contributions=60420)
    assert sim.calculate("esa_income", 2020)[0] == 0


def test_statutory_pay():
    sim = review_home(
        2022,
        12000,
        8200,
        age=60,
        statutory_sick_pay=1000,
        esa_income_reported=7000,
        partner={"age": 70, "state_pension": 8000},
    )
    # Schedule 8 para 4(a): 14492.40 - 9000 + (143.39 - 70.35).
    assert sim.calculate("esa_income", 2022)[0] == pytest.approx(5565.4400, abs=0.001)


@pytest.mark.parametrize(
    "carer,pension,award", [(True, 9573, 3229.2000), (False, 10197, 4800)]
)
def test_partial_band(carer, pension, award):
    # Six payments each of £21.56 and £27.36 leave £109.9996 or £103.9996.
    sim = review_home(
        2015, 10800, pension, carer=carer, is_in_contracted_out_pension_scheme=True
    )
    for month in range(1, 13):
        sim.set_input(
            "ni_class_1_contracted_out_earnings",
            f"2015-{month:02}",
            [414 if 4 <= month <= 9 else 0],
        )
    variable = "carers_allowance" if carer else "esa_income"
    assert sim.calculate(variable, 2015)[0] == pytest.approx(award, abs=0.001)


def test_ordinary_carer_yearly_convention():
    # Existing annual deduction £280.90 leaves £131.90 a week.
    sim = review_home(2022, 12000, 9720, carer=True)
    assert sim.calculate("carers_allowance", 2022)[0] == pytest.approx(
        3624.4000, abs=0.001
    )


@pytest.mark.parametrize(
    "limit", [20, 104, 115.50, 131.50, 140, 152, 167, 183.50, 195.50, 203.50]
)
def test_weekly_grid(limit):
    # Use 2026 so even profit alone incurs no Class 2. Supply the upper
    # limit independently of the wage. At 16 hours only £20 applies.
    families, expected = [], []
    for offset in range(-60, 61):
        total = round(limit * 5200) + offset
        for pay in (total, 0, total // 3):
            member = worker(
                pay,
                total - pay,
                hours=16 if limit == 20 else 15,
                esa_exempt_work_higher_earnings_limit=limit,
                carers_allowance_earnings=204 * 52 + offset / 100,
            )
            families.append(([member], {}, {}))
            expected.append(offset >= 52)
    sim = simulate(2026, families)
    np.testing.assert_array_equal(sim.calculate(WORKING, 2026), expected)
    excess = sim.calculate("carers_allowance_weekly_earnings_above_limit", 2026)
    np.testing.assert_array_equal(excess > 0, expected)
