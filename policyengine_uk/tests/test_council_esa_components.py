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


@pytest.mark.parametrize(
    "work_decision,award",
    [(False, 1048.04), (True, 648.92)],
)
def test_merton_uprated_single_esa(work_decision, award):
    # 2030/2026 benefit CPI ratio = 1.11561364.
    # Uprate £95.55 plus either £50.35 + £22 or £37.95 from 2026.
    # Deduct 20% of the excess of £12,000 over 52 weekly amounts.
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=40,
                private_pension_income=8000,
                esa_contrib=4000,
                uc_limited_capability_for_work=work_decision,
            )
        },
        year=2030,
    )
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2030)[
        0
    ] == pytest.approx(award, abs=0.01)


def test_merton_uprated_partner_support():
    # Uprate £150.15 + £50.35 from 2026. The £20 disregard stays fixed.
    sim = family(
        "MERTON",
        {
            "worker": dict(age=45, employment_income=12000, weekly_hours=20),
            "partner": dict(age=45, esa_contrib=4000),
        },
        year=2030,
    )
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2030)[
        0
    ] == pytest.approx(838.12, abs=0.01)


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
        ("KINGSTON_UPON_THAMES", 2025, 92.05, 36.55, 48.50),
        ("KINGSTON_UPON_THAMES", 2026, 95.55, 37.95, 50.35),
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
    component = support_rate if support else work_rate
    assert sim.calculate("council_tax_reduction_esa_component", year)[
        0
    ] == pytest.approx(52 * component, abs=0.01)
    enhanced = {2023: 19.55, 2024: 20.85, 2025: 21.20, 2026: 22}
    weekly = personal + component + (enhanced[year] if support else 0)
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
            "worker": dict(age=40, is_council_tax_reduction_applicant=True),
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
    "past,credits,decision,weekly",
    [
        (True, True, True, 37.10),
        (False, True, True, 5),
        (True, False, False, 5),
        (True, True, False, 5),
    ],
)
def test_newham_worker_at_16_hours(past, credits, decision, weekly):
    sim = family(
        "NEWHAM",
        {
            "worker": dict(
                age=40,
                employment_income=8000,
                weekly_hours=16,
                had_main_phase_esa_claim=past,
                uc_limited_capability_for_work=decision,
                receives_limited_capability_for_work_credits=credits,
            )
        },
    )
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)


@pytest.mark.parametrize(
    "expenses,weekly",
    [(9000, 37.10), (9070.79, 37.10), (9070.80, 37.10), (9070.81, 20), (9100, 20)],
)
def test_kingston_incapacitated_partner(expenses, weekly):
    # Schedule 7 para 18(3). After both disregards £9,070.80 remains.
    sim = family(
        "KINGSTON_UPON_THAMES",
        {
            "worker": dict(age=40, employment_income=11000, weekly_hours=30),
            "partner": dict(
                age=42,
                had_main_phase_esa_claim=True,
                uc_limited_capability_for_work=True,
                receives_limited_capability_for_work_credits=True,
            ),
            "child": dict(age=5, childcare_expenses=expenses),
        },
    )
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)


@pytest.mark.parametrize(
    "age,esa,inputs,weekly",
    [
        (
            40,
            1000,
            dict(
                uc_limited_capability_for_work=False,
                esa_includes_support_component=False,
                uc_limited_capability_for_WRA=False,
            ),
            95.55,
        ),
        (40, 1000, {}, 95.55 + 50.35 + 22),
        (
            40,
            1000,
            dict(
                # Negative answers alone cannot indicate assessment in progress.
                esa_includes_support_component=False,
                uc_limited_capability_for_work=False,
                uc_limited_capability_for_WRA=False,
            ),
            95.55,
        ),
        (
            42,
            0,
            dict(
                had_main_phase_esa_claim=True,
                uc_limited_capability_for_work=True,
                receives_limited_capability_for_work_credits=True,
                esa_includes_support_component=True,
                uc_limited_capability_for_WRA=False,
            ),
            95.55 + 37.95,
        ),
        (
            22,
            4000,
            dict(
                is_disabled_for_benefits=True,
                uc_limited_capability_for_work=True,
                uc_limited_capability_for_WRA=False,
                esa_includes_support_component=False,
            ),
            95.55 + 37.95,
        ),
        *[
            (
                age,
                4000,
                dict(
                    uc_limited_capability_for_work=True,
                    esa_includes_support_component=False,
                ),
                95.55 + 37.95,
            )
            for age in (22, 24, 25)
        ],
        (40, 4000, dict(esa_includes_support_component=True), 95.55 + 50.35 + 22),
    ],
)
def test_merton_decision(age, esa, inputs, weekly):
    income = 8000 if esa == 1000 else 10000
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=age, esa_contrib=esa, private_pension_income=income - esa, **inputs
            )
        },
    )
    assert [
        sim.calculate(name, 2026)[0]
        for name in (
            "council_tax_reduction_applicable_amount",
            "simulated_council_tax_reduction_benunit",
        )
    ] == pytest.approx(
        [52 * weekly, 1500 - 0.2 * max(0, income - 52 * weekly)], abs=0.01
    )


@pytest.mark.parametrize("applicant", [True, False])
def test_lcw_disability_premium(applicant):
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=40,
                is_council_tax_reduction_applicant=applicant,
                is_disabled_for_benefits=True,
                esa_contrib=4000,
                uc_limited_capability_for_work=True,
                uc_limited_capability_for_WRA=False,
            ),
            "other": dict(age=42, is_council_tax_reduction_applicant=not applicant),
        },
    )
    assert sim.calculate("council_tax_reduction_applicable_amount", 2026)[
        0
    ] == pytest.approx(52 * (150.15 + (37.95 if applicant else 64)), abs=0.01)


@pytest.mark.parametrize(
    "inputs,weekly",
    [
        (
            dict(
                had_main_phase_esa_claim=True,
                receives_limited_capability_for_work_credits=True,
            ),
            0,
        ),
        (dict(esa_contrib=4000, is_disabled_for_benefits=True), 50.35),
        (dict(has_converted_esa_award=True), 37.95),
        (
            dict(has_converted_esa_award=True, esa_includes_support_component=True),
            50.35,
        ),
    ],
)
def test_decision_evidence(inputs, weekly):
    sim = family("MERTON", {"adult": dict(age=40, **inputs)})
    assert sim.calculate("council_tax_reduction_esa_component", 2026)[
        0
    ] == pytest.approx(52 * weekly, abs=0.01)


@pytest.mark.parametrize("inputs", [{}, dict(esa_includes_support_component=True)])
def test_kingston_couple_with_support(inputs):
    sim = family(
        "KINGSTON_UPON_THAMES",
        {
            "applicant": dict(age=40, esa_contrib=4000, **inputs),
            "worker": dict(age=40, employment_income=12000, weekly_hours=20),
        },
    )
    amount = 52 * (150.15 + 31.40 + 50.35)
    income = 16000 - 52 * 20
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(1500 - 0.2 * (income - amount), abs=0.01)


@pytest.mark.parametrize(
    "area,maximum,taper", [("MERTON", 1500, 0.2), ("NEWHAM", 1500 * 0.70, 0.25)]
)
def test_worker_with_current_esa(area, maximum, taper):
    sim = family(
        area,
        {
            "adult": dict(
                age=40, employment_income=5200, weekly_hours=16, esa_contrib=4000
            )
        },
    )
    income = 9200 - 52 * (20 + 17.10)
    amount = 52 * (95.55 + 50.35 + 22)
    assert sim.calculate("council_tax_reduction_working_age_earnings_disregard", 2026)[
        0
    ] == pytest.approx(52 * 37.10, abs=0.01)
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(maximum - taper * max(0, income - amount), abs=0.01)


@pytest.mark.parametrize("past", [False, True])
def test_merton_lcw_without_current_esa(past):
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=40,
                is_disabled_for_benefits=True,
                private_pension_income=9000,
                uc_limited_capability_for_work=True,
                had_main_phase_esa_claim=past,
            )
        },
    )
    amount = 52 * (95.55 + (37.95 if past else 0))
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(1500 - 0.2 * (9000 - amount), abs=0.01)


@pytest.mark.parametrize(
    "area,year,hours,award",
    [
        ("MERTON", 2026, 20, 727.28),
        ("NEWHAM", 2026, 20, 84.10),
        ("NEWHAM", 2023, 20, 318.32),
        ("MERTON", 2026, 30, 727.28),
    ],
)
def test_disabled_worker_with_esa_applicant(area, year, hours, award):
    # Schedule 7 para 18(2)(b)(iv). The partners meet different conditions.
    sim = family(
        area,
        {
            "applicant": dict(
                age=45, is_council_tax_reduction_applicant=True, esa_contrib=4000
            ),
            "worker": dict(
                age=45,
                is_disabled_for_benefits=True,
                pip_dl_category="STANDARD",
                employment_income=14000,
                weekly_hours=hours,
            ),
        },
        year,
    )
    assert sim.calculate("simulated_council_tax_reduction_benunit", year)[
        0
    ] == pytest.approx(award, abs=0.01)


def test_childcare_with_unselected_main_phase_partner():
    # Merton para 58(10) and Schedule 7 para 18(3).
    sim = family(
        "MERTON",
        {
            "worker": dict(
                age=45,
                is_council_tax_reduction_applicant=True,
                is_disabled_for_benefits=True,
                pip_dl_category="STANDARD",
                employment_income=9500,
                weekly_hours=30,
                private_pension_income=8000,
            ),
            "partner": dict(age=45, esa_contrib=4000),
            "child": dict(age=5, childcare_expenses=9000),
        },
    )
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(1500, abs=0.01)
    # Paragraph 57 takes all remaining pay, leaving £8,000 pension and
    # £4,000 ESA below the applicable amount. Check the pre-care award too.
    income = sim.calculate("council_tax_reduction_applicable_income", 2026)[0]
    amount = sim.calculate("council_tax_reduction_applicable_amount", 2026)[0]
    pay = sim.calculate("council_tax_reduction_working_age_earned_income", 2026)[0]
    disregard = sim.calculate(
        "council_tax_reduction_working_age_earnings_disregard", 2026
    )[0]
    assert disregard == pytest.approx(52 * 20, abs=0.01)
    assert income == pytest.approx(12000, abs=0.01)
    before = 1500 - 0.2 * (income + pay - disregard - amount)
    assert before == pytest.approx(1022.47, abs=0.01)


@pytest.mark.parametrize(
    "answers,award",
    [
        (
            dict(
                esa_includes_support_component=True, uc_limited_capability_for_work=True
            ),
            846.16,
        ),
        (
            # A positive work decision identifies the work group without support.
            dict(
                uc_limited_capability_for_WRA=False,
                uc_limited_capability_for_work=True,
                esa_includes_support_component=False,
            ),
            488.40,
        ),
        (
            dict(
                # Negative answers alone cannot indicate assessment in progress.
                esa_includes_support_component=False,
                uc_limited_capability_for_work=False,
                uc_limited_capability_for_WRA=False,
            ),
            93.72,
        ),
    ],
)
def test_merton_explicit_esa_answers(answers, award):
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=40, private_pension_income=8000, esa_contrib=4000, **answers
            )
        },
    )
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("area", ["MERTON", "KINGSTON_UPON_THAMES"])
def test_workers_answer_does_not_change_partners_esa(area):
    sim = family(
        area,
        {
            "worker": dict(
                age=45,
                employment_income=12000,
                weekly_hours=20,
                uc_limited_capability_for_work=False,
            ),
            "partner": dict(age=45, esa_contrib=4000),
        },
    )
    # Schedule 3 couple allowance and support, Schedule 7 £20 disregard.
    award = 1500 - 0.2 * (16000 - 52 * (20 + 150.15 + 50.35))
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(award, abs=0.01)


def test_other_households_answer_does_not_change_esa():
    sim = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {2026: 40},
                    "private_pension_income": {2026: 8000},
                    "esa_contrib": {2026: 4000},
                },
                "other": {
                    "age": {2026: 40},
                    "uc_limited_capability_for_work": {2026: True},
                },
            },
            "benunits": {
                name: {
                    "members": [name],
                    "would_claim_uc": {2026: False},
                    "would_claim_council_tax_reduction": {2026: True},
                }
                for name in ("adult", "other")
            },
            "households": {
                name: {
                    "members": [name],
                    "region": {2026: "LONDON"},
                    "local_authority": {2026: area},
                    "council_tax": {2026: 1500},
                }
                for name, area in (("adult", "MERTON"), ("other", "CAMDEN"))
            },
        }
    )
    award = 1500 - 0.2 * (12000 - 52 * (95.55 + 50.35 + 22))
    assert sim.calculate("simulated_council_tax_reduction_benunit", 2026)[
        0
    ] == pytest.approx(award, abs=0.01)


def test_negative_answers_alone_keep_main_phase_support():
    sim = family(
        "MERTON",
        {
            "adult": dict(
                age=40,
                esa_contrib=4000,
                uc_limited_capability_for_work=False,
                uc_limited_capability_for_WRA=False,
            )
        },
    )
    assert sim.calculate("council_tax_reduction_esa_component", 2026)[
        0
    ] == pytest.approx(52 * 50.35, abs=0.01)
