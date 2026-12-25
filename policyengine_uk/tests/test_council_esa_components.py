"""Schedule 3 components and Schedule 7 earnings disregards, 52 weeks."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def family(area, people, year=2026, **benefits):
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_uc": {year: False},
                    "would_claim_council_tax_reduction": {year: True},
                    **{key: {year: value} for key, value in benefits.items()},
                }
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: "LONDON"},
                    "local_authority": {year: area},
                    "council_tax": {year: 1500},
                }
            },
        }
    )


def test_merton_couple_with_credits_only():
    sim = family(
        "MERTON",
        {
            "worker": dict(age=40, employment_income=12000, weekly_hours=16),
            "partner": dict(
                age=42,
                private_pension_income=6000,
                receives_limited_capability_for_work_credits=True,
                had_main_phase_esa_claim=True,
                uc_limited_capability_for_work=True,
            ),
            "child": dict(age=12),
        },
        # Supply the working-age child amount omitted by the shared formula
        # to isolate the Schedule 3 ESA change.
        council_tax_reduction_premiums=52 * 87.88,
    )
    disregard = 52 * 20
    income = 18000 - disregard
    amount = 52 * (150.15 + 87.88 + 37.95)
    award = 1500 - 0.2 * (income - amount)
    assert [
        sim.calculate(name, 2026)[0]
        for name in (
            "council_tax_reduction_working_age_earnings_disregard",
            "council_tax_reduction_applicable_income",
            "council_tax_reduction_applicable_amount",
            "simulated_council_tax_reduction_benunit",
        )
    ] == pytest.approx([disregard, income, amount, award], abs=0.01)


@pytest.mark.parametrize("support", [False, True])
@pytest.mark.parametrize(
    "area,year,personal,work_rate,support_rate",
    [
        ("MERTON", 2025, 92.05, 36.55, 48.50),
        ("MERTON", 2026, 95.55, 37.95, 50.35),
        ("NEWHAM", 2023, 84.80, 33.70, 44.70),
        ("NEWHAM", 2024, 90.50, 35.95, 47.70),
        ("NEWHAM", 2025, 92.05, 36.55, 48.50),
        ("NEWHAM", 2026, 95.55, 37.95, 50.35),
        ("KINGSTON_UPON_THAMES", 2025, 92.05, 29.55, 39.20),
        ("KINGSTON_UPON_THAMES", 2026, 95.55, 29.55, 39.20),
    ],
)
def test_single_contributory_esa(
    area, year, personal, work_rate, support_rate, support
):
    # Schedule 3 paras 23-24. Newham incorporates HB Schedule 3 paras 25-26.
    sim = family(
        area,
        {
            "adult": dict(
                age=40,
                esa_contrib=4000,
                esa_includes_support_component=support,
                uc_limited_capability_for_work=not support,
            )
        },
        year,
    )
    weekly = personal + (support_rate if support else work_rate)
    assert sim.calculate("council_tax_reduction_applicable_amount", year)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)


def test_applicants_component_takes_priority():
    sim = family(
        "MERTON",
        {
            "partner": dict(
                age=45, esa_contrib=4000, esa_includes_support_component=True
            ),
            "applicant": dict(
                age=40,
                is_council_tax_reduction_applicant=True,
                esa_contrib=4000,
                esa_includes_support_component=False,
                uc_limited_capability_for_work=True,
            ),
        },
    )
    assert sim.calculate("council_tax_reduction_applicable_amount", 2026)[
        0
    ] == pytest.approx(52 * (150.15 + 37.95), abs=0.01)


def test_disability_premium_excludes_component():
    sim = family(
        "MERTON",
        {
            "worker": dict(age=40),
            "partner": dict(
                age=42, esa_contrib=4000, esa_includes_support_component=True
            ),
        },
        disability_premium=3000,
    )
    assert sim.calculate("council_tax_reduction_applicable_amount", 2026)[
        0
    ] == pytest.approx(52 * 150.15 + 3000, abs=0.01)


@pytest.mark.parametrize(
    "area,age,benefits",
    [
        ("WANDSWORTH", 40, {}),
        ("MERTON", 80, {}),
        ("NEWHAM", 40, {"universal_credit": 1000}),
    ],
)
def test_outside_scheme(area, age, benefits):
    sim = family(
        area,
        {"adult": dict(age=age, esa_contrib=4000, esa_includes_support_component=True)},
        **benefits,
    )
    assert sim.calculate("council_tax_reduction_esa_component", 2026)[0] == 0
    assert sim.calculate("council_tax_reduction_applicable_amount", 2026)[
        0
    ] == pytest.approx(52 * (256 if age == 80 else 95.55), abs=0.01)


@pytest.mark.parametrize(
    "past,credits,weekly", [(True, True, 37.10), (False, True, 5), (True, False, 5)]
)
def test_newham_worker_at_16_hours(past, credits, weekly):
    sim = family(
        "NEWHAM",
        {
            "worker": dict(
                age=40,
                employment_income=8000,
                weekly_hours=16,
                had_main_phase_esa_claim=past,
                receives_limited_capability_for_work_credits=credits,
            )
        },
    )
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)


@pytest.mark.parametrize("expenses,weekly", [(9000, 37.10), (9100, 20)])
def test_kingston_incapacitated_partner(expenses, weekly):
    # Schedule 7 para 18(3). After both disregards £9,070.80 remains.
    sim = family(
        "KINGSTON_UPON_THAMES",
        {
            "worker": dict(age=40, employment_income=11000, weekly_hours=30),
            "partner": dict(
                age=42,
                had_main_phase_esa_claim=True,
                receives_limited_capability_for_work_credits=True,
            ),
            "child": dict(age=5, childcare_expenses=expenses),
        },
    )
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)
