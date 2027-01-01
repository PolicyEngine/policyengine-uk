"""Payday deductions and the annual equivalent of ESA limits."""

import numpy as np
import pytest

from policyengine_uk.tests.test_esa_permitted_work_exact_limit import simulate

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def claimant(year, person, household=None):
    return simulate(
        year, [([{"age": 35, **person}], {"would_claim_uc": False}, household or {})]
    )


@pytest.mark.parametrize(
    "home", [{}, {"region": "WALES", "rent": 6500, "council_tax": 1800}]
)
def test_contracted_out_carer(home):
    # (752 - 672) * 12% - (752 - 486) * 1.4% = 5.876 -> 5.88.
    # (9024 - 12 * 5.88 - 3232.46) / 52 exceeds £110.01.
    sim = claimant(
        2015,
        dict(
            employment_income=9024,
            employee_pension_contributions=6464.92,
            is_in_contracted_out_pension_scheme=True,
            care_hours=40,
        ),
        home,
    )
    assert sim.calculate("carers_allowance", 2015)[0] == 0


@pytest.mark.parametrize(
    "pay, pension, primary, band, annual, award",
    [
        # Reg 96(3): pay less twelve actual payments and half the pension.
        # Reg 3(a): £5408.34 / 52 = £104.0065 counts as £104.
        (9024, 7090.20, 5.88, None, 5408.3400, 4800),
        (9024, 7090.88, 5.88, None, 5408.0000, 4800),
        (9024, 7091.40, 5.88, None, 5407.7400, 4800),
        (9024, 6464.92, 5.88, None, 5720.9800, 0),
        (9024.12, 6464.92, 5.88, None, 5721.1000, 0),
        # Two £450 jobs below the threshold versus one £900 job.
        (10800, 10320, 0, 0, 5640.0000, 0),
        (10800, 10320.12, 0, 0, 5639.9400, 0),
        (10800, 10320, 21.56, 414, 5381.2800, 5311.80),
        (10800, 10320.12, 21.56, 414, 5381.2200, 5311.80),
    ],
)
def test_entered_contributions(pay, pension, primary, band, annual, award):
    sim = claimant(
        2015,
        dict(
            employment_income=pay,
            employee_pension_contributions=pension,
            is_in_contracted_out_pension_scheme=True,
            care_hours=40 if pension == 6464.92 else 0,
            hours_worked=15 * 52,
            esa_income_reported=4800 if band is None else 5311.80,
        ),
    )
    for month in range(1, 13):
        period = f"2015-{month:02}"
        sim.set_input("ni_class_1_employee_primary", period, [primary])
        if band is not None:
            sim.set_input("ni_class_1_contracted_out_earnings", period, [band])
    assert sim.calculate("esa_income", 2015)[0] == pytest.approx(award, abs=0.001)
    assert sim.calculate("esa_exempt_work_earnings", 2015)[0] == pytest.approx(
        annual / 52, abs=0.00001
    )


@pytest.mark.parametrize("hours", [15, 15.9])
@pytest.mark.parametrize("pension", [4111.52, 4111.54])
def test_july_threshold(hours, pension):
    sim = claimant(
        2022,
        dict(
            employment_income=9972,
            employee_pension_contributions=pension,
            hours_worked=hours * 52,
            esa_income_reported=4800,
        ),
    )
    # Only April to June charge (831 - 823) * 13.25% = £1.06.
    assert sim.calculate("esa_income", 2022)[0] == 0
    assert sim.calculate("esa_exempt_work_earnings", 2022)[0] == pytest.approx(
        (9972 - 3.18 - pension / 2) / 52, abs=0.00001
    )


@pytest.mark.parametrize(
    "year,higher,paid_pension", [(2022, 152, 9917.46), (2023, 167, 8536.64)]
)
@pytest.mark.parametrize("hours", [15, 15.9, 16])
def test_annual_halfpenny(year, higher, paid_pension, hours):
    limit = higher if hours < 16 else 20
    families = []
    for excess in (0, 0.005):
        cases = [
            dict(esa_exempt_work_earnings=limit + excess / 52),
            dict(
                employment_income=limit * 52 + 160,
                employee_pension_contributions=320 - 2 * excess,
                is_full_year_category_a_director=True,
            ),
        ]
        if hours == 15:
            # £13,002 less £139.27 or £49.68 NI and half the pension.
            cases.append(
                dict(
                    employment_income=13002,
                    employee_pension_contributions=paid_pension - 2 * excess,
                    is_full_year_category_a_director=True,
                )
            )
        for person in cases:
            person.update(age=35, hours_worked=hours * 52, esa_income_reported=4800)
            families.append(([person], {"would_claim_uc": False}, {}))
    sim = simulate(year, families)
    # Reg 3(a) disregards the annual halfpenny divided by 52.
    np.testing.assert_array_equal(
        sim.calculate("esa_income", year), [4800] * len(families)
    )
