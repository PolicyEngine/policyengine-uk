"""National Insurance where a reform puts an upper limit below the lower one.

SSCBA 1992 s. 8(1) charges the main percentage on earnings that exceed the
primary threshold but not the upper earnings limit, and the additional
percentage on earnings that exceed the limit. With the limit at or below the
threshold no earnings are in the main band. A contribution is payable only on
pay that exceeds the primary threshold (s. 6(1)(a)). Class 4 has the same two
bands (s. 15(3)), with no such condition.

2026-27: the primary threshold is £241.73 a week, £12,569.96 a year, and the
rates are 8% and 2%. Class 4 starts at £12,570, at 6% and 2%.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

NI = "gov.hmrc.national_insurance"
PRIMARY_THRESHOLD = f"{NI}.class_1.employee_scale[1].threshold"
UPPER_LIMIT = f"{NI}.class_1.employee_scale[2].threshold"
LOWER_PROFITS_LIMIT = f"{NI}.class_4.contribution_scale[1].threshold"
UPPER_PROFITS_LIMIT = f"{NI}.class_4.contribution_scale[2].threshold"
DIRECTOR_LIMIT = (
    f"{NI}.class_1.directors.full_year_category_a_2022_23.employee_scale[2].threshold"
)


def simulate(people, year, changes):
    names = [f"person {i}" for i in range(len(people))]
    groups = {name: {"members": [name]} for name in names}
    return Simulation(
        situation={
            "people": {
                name: {"age": {year: 35}} | {k: {year: v} for k, v in inputs.items()}
                for name, inputs in zip(names, people)
            },
            "benunits": groups,
            "households": groups,
        },
        reform={
            path: {"2015-01-01.2030-12-31": value} for path, value in changes.items()
        },
    )


@pytest.mark.parametrize(
    "changes, pay, main, additional",
    [
        # No upper limit band at all: 2% of all the pay of those who pay.
        (
            {UPPER_LIMIT: 0},
            [0, 10_000, 30_000, 60_000],
            [0, 0, 0, 0],
            [0, 0, 600, 1_200],
        ),
        # A very large threshold: nobody pays.
        (
            {PRIMARY_THRESHOLD: 10_000_000},
            [0, 30_000, 60_000, 200_000],
            [0, 0, 0, 0],
            [0, 0, 0, 0],
        ),
        # Both at £500 a week, £26,000 a year.
        (
            {PRIMARY_THRESHOLD: 500, UPPER_LIMIT: 500},
            [20_000, 26_000, 30_000, 60_000],
            [0, 0, 0, 0],
            [0, 0, 80, 680],
        ),
        # A threshold of £52,000 a year and a limit of £26,000.
        (
            {PRIMARY_THRESHOLD: 1_000, UPPER_LIMIT: 500},
            [20_000, 40_000, 52_000, 60_000],
            [0, 0, 0, 0],
            [0, 0, 0, 680],
        ),
        # Not crossed: £26,000 to £52,000 at 8%, and 2% above it.
        (
            {PRIMARY_THRESHOLD: 500, UPPER_LIMIT: 1_000},
            [20_000, 30_000, 52_000, 60_000],
            [0, 320, 2_080, 2_080],
            [0, 0, 0, 160],
        ),
    ],
)
def test_employee_contributions(changes, pay, main, additional):
    simulation = simulate([{"employment_income": p} for p in pay], 2026, changes)
    for variable, expected in (
        ("ni_class_1_employee_primary", main),
        ("ni_class_1_employee_additional", additional),
        ("ni_class_1_employee", np.add(main, additional)),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, 2026), expected, atol=0.01, err_msg=variable
        )


@pytest.mark.parametrize(
    "limit, main, additional",
    [
        # 2.73% of all the pay of the one who earns over £11,908.
        (0, [0, 0, 0], [0, 0, 819]),
        # 2.73% of the 20,000 over £10,000, and nothing for pay of £11,000.
        (10_000, [0, 0, 0], [0, 0, 546]),
        # The limit at the threshold: 2.73% of 18,092.
        (11_908, [0, 0, 0], [0, 0, 493.9116]),
        # In law, 12.73% of 18,092.
        (50_270, [0, 0, 2_303.1116], [0, 0, 0]),
    ],
)
def test_a_directors_annual_contributions(limit, main, additional):
    people = [
        {"employment_income": pay, "is_full_year_category_a_director": True}
        for pay in (10_000, 11_000, 30_000)
    ]
    simulation = simulate(people, 2022, {DIRECTOR_LIMIT: limit})
    for variable, expected in (
        ("ni_class_1_employee_primary", main),
        ("ni_class_1_employee_additional", additional),
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, 2022), expected, atol=0.01, err_msg=variable
        )


def test_contributions_taken_off_pay_for_the_esa_limits():
    # £200 a week is under the primary threshold and the personal allowance.
    # £26,000 a year bears 13,430 x 20% = 2,686 of tax and 2% = 520 of
    # National Insurance, which leaves 22,794, or £438.35 a week.
    people = [{"employment_income": pay} for pay in (10_400, 26_000)]
    simulation = simulate(people, 2026, {UPPER_LIMIT: 0})
    np.testing.assert_allclose(
        simulation.calculate("esa_exempt_work_earnings", 2026),
        [200, 22_794 / 52],
        atol=0.01,
    )


@pytest.mark.parametrize(
    "changes, profit, main, total",
    [
        # 2% of all the profits.
        ({UPPER_PROFITS_LIMIT: 0}, [0, 10_000, 30_000], [0, 0, 0], [0, 200, 600]),
        # 2% of profits above £20,000, and 6% of none.
        (
            {LOWER_PROFITS_LIMIT: 25_000, UPPER_PROFITS_LIMIT: 20_000},
            [15_000, 22_000, 30_000],
            [0, 0, 0],
            [0, 40, 200],
        ),
    ],
)
def test_class_4_contributions(changes, profit, main, total):
    people = [{"self_employment_income": p} for p in profit]
    simulation = simulate(people, 2026, changes)
    for variable, expected in (("ni_class_4_main", main), ("ni_class_4", total)):
        np.testing.assert_allclose(
            simulation.calculate(variable, 2026), expected, atol=0.01, err_msg=variable
        )


def test_the_annual_maximum_for_an_employee_with_profits():
    # Pay and profits of £30,000 each, both upper limits nil: 2% of each. The
    # maximum of regulation 100 leaves the 2% on profits whole.
    people = [{"employment_income": 30_000, "self_employment_income": 30_000}]
    simulation = simulate(people, 2026, {UPPER_LIMIT: 0, UPPER_PROFITS_LIMIT: 0})
    assert simulation.calculate("ni_class_1_employee", 2026)[0] == pytest.approx(
        600, abs=0.01
    )
    assert simulation.calculate("ni_class_4", 2026)[0] == pytest.approx(600, abs=0.01)
