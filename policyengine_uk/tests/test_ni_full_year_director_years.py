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


def two_employees(year, reform=None):
    """A full-year director and another employee, each paid 30,000."""
    people = {
        name: {
            "age": {year: 40},
            "employment_income": {year: 30_000},
            "is_full_year_category_a_director": {year: director},
        }
        for name, director in [("director", True), ("employee", False)]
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
