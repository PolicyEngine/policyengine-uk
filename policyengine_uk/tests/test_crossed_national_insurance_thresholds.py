"""National Insurance where a reform puts an upper limit below the lower one.

SSCBA 1992 s. 8(1) charges the main percentage on earnings that exceed the
primary threshold but not the upper earnings limit, and the additional
percentage on earnings that exceed the limit. With the limit at or below the
threshold no earnings are in the main band. A contribution is payable only on
pay that exceeds the primary threshold (s. 6(1)(a)). Class 4 has the same two
bands (s. 15(3)), with no such condition.

2026-27: regulations 10 and 11 set £242 weekly, £1,048 monthly and £12,570
annually. The model approximates the main band using £241.73 a week or
£12,569.96 a year. Employee rates are 8% and 2%. Class 4 starts at £12,570, at 6% and 2%.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

NI = "gov.hmrc.national_insurance"
PRIMARY_THRESHOLD = f"{NI}.class_1.employee_scale[1].threshold"
UPPER_LIMIT = f"{NI}.class_1.employee_scale[2].threshold"
LOWER_PROFITS_LIMIT = f"{NI}.class_4.contribution_scale[1].threshold"
UPPER_PROFITS_LIMIT = f"{NI}.class_4.contribution_scale[2].threshold"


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
    "year,changes,expected",
    [
        # £823 monthly until July, £1,048 thereafter. Above both,
        # seven paydays at 3.25% and five at 2%.
        (
            2022,
            {},
            [0, 3 * 824 * 0.0325, 97.50, 102.18, 1049 * (7 * 0.0325 + 5 * 0.02)],
        ),
        (2026, {}, [0, 0, 0, 0, 251.76]),
        (2026, {f"{NI}.class_1.employee_scale[1].rate": 0.02}, [0, 0, 0, 0, 251.76]),
        (2026, {f"{NI}.class_1.employee_scale[2].rate": 0.12}, [0, 0, 0, 0, 1510.56]),
    ],
)
def test_monthly_liability_for_employees_esa_and_uc(year, changes, expected):
    pay = [9_876, 9_888, 12_000, 12_576, 12_588]
    people = [{"employment_income": p, "uc_minimum_income_floor_gross": p} for p in pay]
    employee_option = (
        "gov.dwp.universal_credit.means_test.minimum_income_floor."
        "self_employed_national_insurance"
    )
    simulation = simulate(
        people, year, {UPPER_LIMIT: 0, employee_option: False, **changes}
    )
    for variable in (
        "ni_class_1_employee",
        "uc_minimum_income_floor_national_insurance",
    ):
        np.testing.assert_allclose(
            simulation.calculate(variable, year), expected, atol=0.01
        )
    # 20% PAYE above £12,570. Compare annual deductions to the penny.
    net_pay = np.array(pay) - [0, 0, 0, 1.20, 3.60] - expected
    if year == 2022:
        # SI 2001/1004 reg 12(1): £1,049 x 3.25% rounds to £34.09
        # on seven paydays, then £1,049 x 2% is £20.98 on five.
        net_pay[-1] = 12_588 - 3.60 - 7 * 34.09 - 5 * 20.98
    np.testing.assert_allclose(
        52 * simulation.calculate("esa_exempt_work_earnings", year), net_pay, atol=0.01
    )
    if year == 2022:
        for month, amount in (("2022-06", 32.50), ("2022-07", 0)):
            assert simulation.calculate("ni_class_1_employee", month)[
                2
            ] == pytest.approx(amount)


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


def test_scottish_child_payment_follows_new_uc_entitlement():
    people = {
        name: {"age": {2026: age}, "employment_income": {2026: pay}}
        for name, age, pay in [
            ("parent", 38, 23_891),
            ("partner", 37, 0),
            ("child", 14, 61),
            ("adult", 21, 0),
        ]
    }
    people["parent"].update(
        self_employment_income={2026: 10_640}, savings_interest_income={2026: 1_500}
    )
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {"members": ["parent", "partner", "child"]},
                "other": {"members": ["adult"]},
            },
            "households": {
                "home": {"members": list(people), "region": {2026: "SCOTLAND"}}
            },
        },
        reform={path: {"2026": 0} for path in (UPPER_LIMIT, UPPER_PROFITS_LIMIT)},
    )
    assert simulation.calculate("universal_credit", 2026)[0] > 0
    # SSI 2020/351: UC qualifies the 14-year-old for £28.20 per week.
    np.testing.assert_allclose(
        simulation.calculate("scottish_child_payment", 2026),
        [0, 0, 52 * 28.20, 0],
        atol=0.01,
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


@pytest.mark.parametrize(
    "year,pay,profits,expected",
    [
        # Case 1: 6% of £12,570 caps the 2% charge at £754.20.
        (
            2026,
            30_000,
            [37_700, 37_720, 75_420, 100_000],
            [754, 754.20, 754.20, 754.20],
        ),
        # 9.73% of £11,908 plus one week of Class 2.
        (2022, 30_000, [100_000], [1_161.80]),
        (2023, 15_000, [10_000], [200]),
    ],
)
def test_case_one_with_crossed_profits_limits(year, pay, profits, expected):
    people = [{"employment_income": pay, "self_employment_income": p} for p in profits]
    simulation = simulate(people, year, {UPPER_LIMIT: 0, UPPER_PROFITS_LIMIT: 0})
    np.testing.assert_allclose(
        simulation.calculate("ni_class_4", year), expected, atol=0.01
    )


@pytest.mark.parametrize(
    "variable",
    [
        "pension_credit_self_employment_deductions",
        "council_tax_reduction_scotland_self_employment_deductions",
    ],
)
def test_the_notional_deductions_from_profits(variable):
    # Income Tax of (30,000 - 12,570) x 20% = 3,486, and no Class 4, since no
    # profits lie in the main band.
    people = [{"self_employment_income": 30_000}]
    simulation = simulate(people, 2026, {UPPER_PROFITS_LIMIT: 0})
    assert simulation.calculate(variable, 2026)[0] == pytest.approx(3_486, abs=0.01)
