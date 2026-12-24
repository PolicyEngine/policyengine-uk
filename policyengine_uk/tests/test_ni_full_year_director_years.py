"""Which years have their own National Insurance rates for directors.

The Class 1 rates changed during 2022-23 and 2023-24. For those years the law
gives directors one rate for the whole year: the Health and Social Care Levy
(Repeal) Act 2022 Sch. para 5 and the National Insurance Contributions
(Reduction in Rates) Act 2023 Sch. para 1.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

CLASS_1 = "gov.hmrc.national_insurance.class_1"
SCHEDULES = {
    2022: "full_year_category_a_2022_23",
    2023: "full_year_category_a_2023_24",
}


def two_employees(year, reform=None, directors=(True, False), pay=30_000):
    """A full-year director and another employee, each with the same pay.
    ``directors`` of None leaves the input out."""
    people = {
        name: {
            "age": {year: 40},
            "employment_income": {year: pay},
            **(
                {}
                if directors is None
                else {"is_full_year_category_a_director": {year: director}}
            ),
        }
        for name, director in zip(("director", "employee"), directors or (None, None))
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {f"{name}_unit": {"members": [name]} for name in people},
            "households": {f"{name}_home": {"members": [name]} for name in people},
        },
        reform=reform,
    )


def test_only_two_years_have_a_director_schedule():
    system = CountryTaxBenefitSystem()
    for year in range(2015, 2031):
        directors = system.parameters(
            str(year)
        ).gov.hmrc.national_insurance.class_1.directors
        in_effect = [name for name in SCHEDULES.values() if directors[name].in_effect]
        assert in_effect == ([SCHEDULES[year]] if year in SCHEDULES else [])
    scale = (
        system.parameters("2023")
        .gov.hmrc.national_insurance.class_1.directors[SCHEDULES[2023]]
        .employee_scale
    )
    assert scale.thresholds == [0, 12_570, 50_270]
    assert scale.rates == [0, 0.115, 0.02]


@pytest.mark.parametrize(
    "path, expected_pay",
    [
        # A director's employer pays 14.53% whatever the ordinary rate is, so
        # only the other employee's pay changes. Their employer's cost is
        # 30,000 + 20,900 x 15.05% = 33,145.45, and pay at the same cost is
        # (33,145.45 + 16% x 9,100) / 1.16 = 29,828.84.
        (f"{CLASS_1}.employer_scale[1].rate", [30_000, 29_828.84]),
        # The director's employer's cost is 30,000 + 20,900 x 14.53% =
        # 33,036.77, and pay is (33,036.77 + 16% x 9,100) / 1.16 = 29,735.15.
        (
            f"{CLASS_1}.directors.{SCHEDULES[2022]}.employer_rate",
            [29_735.15, 30_000],
        ),
    ],
)
def test_fixed_employer_cost_uses_each_persons_own_rate(path, expected_pay):
    """Raise one 2022-23 employer rate to 16% and hold employer cost fixed."""
    simulation = two_employees(2022, reform={path: {"2022-01-01.2100-12-31": 0.16}})
    cost = [33_036.77, 33_145.45]
    for variable, expected in [
        ("baseline_employer_cost", cost),
        ("adjusted_employer_cost", cost),
        ("employment_income", expected_pay),
    ]:
        np.testing.assert_allclose(
            simulation.calculate(variable, 2022), expected, rtol=0, atol=0.02
        )


@pytest.mark.parametrize("year", [2021, 2022, 2023, 2024])
@pytest.mark.parametrize("directors", [None, (False, False), (True, False)])
def test_no_reform_leaves_two_peoples_pay_alone(year, directors):
    """Pay changes only where a reform changes an employer rate. In 2022-23 the
    rate is an amount for each person, and it must be compared as one."""
    simulation = two_employees(year, directors=directors)
    change = simulation.calculate("employer_ni_fixed_employer_cost_change", year)
    assert np.all(change == 0)
    pay = simulation.calculate("employment_income", year)
    assert pay.tolist() == [30_000, 30_000]


def test_employer_rate_reform_without_directors():
    """Neither person has the director input. 30,000 + 20,900 x 15.05% =
    33,145.45, and pay at that cost with a 16% rate is 29,828.84. Employee NI
    without the reform is the same for both: 12 months of (2,500 less 52/12 of
    190) x 13.25% on the April threshold."""
    path = f"{CLASS_1}.employer_scale[1].rate"
    reform = {path: {"2022-01-01.2100-12-31": 0.16}}
    pay = two_employees(2022, reform=reform, directors=None).calculate(
        "employment_income", 2022
    )
    np.testing.assert_allclose(pay, [29_828.84] * 2, rtol=0, atol=0.02)
    employee = two_employees(2022, directors=None).calculate(
        "ni_class_1_employee", 2022
    )
    np.testing.assert_allclose(
        employee, [(30_000 - 190 * 52) * 0.1325] * 2, rtol=0, atol=0.02
    )


@pytest.mark.parametrize(
    "year, director, employee",
    [
        # 30,000 of pay, less 3,486 of income tax and the contributions:
        # (30,000 - 12,570) x 11.5% = 2,004.45 for the director and
        # (30,000 - 12,569.96) x 12% = 2,091.60 for the employee.
        (2023, (30_000 - 3_486 - 2_004.45) / 52, (30_000 - 3_486 - 2_091.6048) / 52),
        # (30,000 - 11,908) x 12.73% = 2,303.11 for the director and
        # (30,000 - 9,880) x 13.25% = 2,665.90 for the employee.
        (2022, (30_000 - 3_486 - 2_303.1116) / 52, (30_000 - 3_486 - 2_665.90) / 52),
        # No schedule for directors: (30,000 - 12,569.96) x 8% for both.
        (2024, (30_000 - 3_486 - 1_394.4032) / 52, (30_000 - 3_486 - 1_394.4032) / 52),
    ],
)
def test_esa_takes_a_directors_own_contributions_off_pay(year, director, employee):
    simulation = two_employees(year)
    earnings = simulation.calculate("esa_exempt_work_earnings", year)
    np.testing.assert_allclose(earnings, [director, employee], rtol=0, atol=0.002)


def test_an_ordinary_rate_reform_leaves_a_directors_esa_earnings_alone():
    path = f"{CLASS_1}.employee_scale[1].rate"
    reform = {path: {"2023-01-01.2100-12-31": 0.2}}
    earnings = two_employees(2023, reform=reform).calculate(
        "esa_exempt_work_earnings", 2023
    )
    # The director as before. The employee: (30,000 - 12,569.96) x 20%.
    expected = [(30_000 - 3_486 - 2_004.45) / 52, (30_000 - 3_486 - 3_486.008) / 52]
    np.testing.assert_allclose(earnings, expected, rtol=0, atol=0.002)


def test_a_person_past_pension_age_has_no_contributions_taken_off():
    """No Class 1 is due from State Pension age, director or not."""
    year = 2023
    people = {
        name: {
            "age": {year: 70},
            "employment_income": {year: 30_000},
            "is_full_year_category_a_director": {year: director},
        }
        for name, director in (("director", True), ("employee", False))
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"{name}_unit": {"members": [name]} for name in people},
            "households": {f"{name}_home": {"members": [name]} for name in people},
        }
    )
    earnings = simulation.calculate("esa_exempt_work_earnings", year)
    np.testing.assert_allclose(
        earnings, [(30_000 - 3_486) / 52] * 2, rtol=0, atol=0.002
    )
