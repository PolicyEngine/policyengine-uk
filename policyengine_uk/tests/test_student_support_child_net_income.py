"""A dependent child's net income against the sum in regulation 42(2) of the
Education (Student Support) Regulations 2011, written out by hand for 2026/27."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dfe.student_support_child_net_income import (
    AMOUNTS_IN_BETWEEN,
)

STUDENT = {"age": 40, "is_parent": True, "current_education": "TERTIARY"}
CHILD = {"age": 17, "current_education": "UPPER_SECONDARY"}
CHILDREN = 60


def simulate(children, year=2026):
    """Every child in a family of their own, after the student in it."""
    people, families = {}, {}
    for i, child in enumerate(children):
        people[f"student_{i}"] = STUDENT
        people[f"child_{i}"] = {**CHILD, **child}
        families[f"family_{i}"] = [f"student_{i}", f"child_{i}"]
    return Simulation(
        situation={
            "people": {
                person: {name: {year: value} for name, value in inputs.items()}
                for person, inputs in people.items()
            },
            "benunits": {name: {"members": who} for name, who in families.items()},
            "households": {
                name: {"members": who, "country": {year: "ENGLAND"}}
                for name, who in families.items()
            },
        }
    )


def net_incomes(children, year=2026):
    simulation = simulate(children, year)
    return simulation.calculate("student_support_child_net_income", year)[1::2]


def tax_on(income):
    return 0.20 * max(0, income - 12_570)


def contributions_on(pay):
    return 0.08 * max(0, pay - 12_570)


def payable(entered, on_everything, on_counted):
    """The part of a liability that is payable on the income that counts."""
    if entered is None:
        return on_counted
    return min(entered, max(0, entered - (on_everything - on_counted)))


def expected(child):
    pay, pension = child["employment_income"], child["private_pension_income"]
    sick_pay = child["statutory_sick_pay"]
    benefits = child["esa_contrib_reported"] + child["incapacity_benefit_reported"]
    counted = pay + pension
    tax = payable(
        child.get("income_tax"), tax_on(counted + benefits + sick_pay), tax_on(counted)
    )
    entered = child.get("national_insurance")
    if entered is not None:
        entered = max(0, entered - child["ni_class_3"])
    contributions = payable(
        entered, contributions_on(pay + sick_pay), contributions_on(pay)
    )
    return max(0, counted - tax - contributions)


def drawn_child(rng, enter_tax, enter_contributions):
    def amount(highest, share=0.6):
        return round(rng.uniform(0, highest), 2) if rng.random() < share else 0

    child = {
        "employment_income": amount(22_000, 0.9),
        "private_pension_income": amount(6_000, 0.3),
        "esa_contrib_reported": amount(5_000),
        "incapacity_benefit_reported": amount(3_000, 0.3),
        "statutory_sick_pay": amount(3_000),
        "ni_class_3": amount(900, 0.4),
        "maintenance_expenses": amount(2_000, 0.4),
    }
    if enter_tax:
        child["income_tax"] = amount(rng.choice([300, 4_000]), 0.85)
    if enter_contributions:
        child["national_insurance"] = amount(rng.choice([300, 2_500]), 0.85)
    return child


@pytest.mark.parametrize("enter_tax", [False, True])
@pytest.mark.parametrize("enter_contributions", [False, True])
def test_drawn_children_match_the_sum_by_hand(enter_tax, enter_contributions):
    rng = np.random.default_rng(2604)
    children = [
        drawn_child(rng, enter_tax, enter_contributions) for _ in range(CHILDREN)
    ]
    assert net_incomes(children) == pytest.approx(
        [expected(child) for child in children], abs=0.01
    )


@pytest.mark.parametrize(
    "liability, amount",
    [
        # The amounts the model works out: 20% and 8% of 430.
        ("income_tax", 86),
        ("income_tax_before_winter_fuel_payment_charge", 86),
        ("income_tax_pre_charges", 86),
        ("earned_income_tax", 86),
        ("national_insurance", 34.40),
        ("ni_class_1_employee", 34.40),
        ("ni_class_1_employee_primary", 34.40),
    ],
)
def test_entering_the_worked_out_liability_changes_nothing(liability, amount):
    child = {"employment_income": 12_000, "statutory_sick_pay": 1_000}
    assert net_incomes([child, {**child, liability: amount}])[1] == pytest.approx(
        12_000, abs=0.01
    )


@pytest.mark.parametrize(
    "entered",
    [
        {"employment_benefits": 1_000},
        {"taxable_employment_income": 13_000},
        {"net_income_before_trade_loss_relief": 13_000},
        {"net_income": 13_000},
        {"adjusted_net_income": 13_000},
        {"earned_taxable_income": 430},
        {"ni_class_1_income": 13_000},
        {
            "taxable_employment_income": 13_000,
            "ni_class_1_income": 13_000,
            "income_tax": 86,
            "national_insurance": 34.40,
        },
    ],
)
def test_entering_a_worked_out_amount_of_pay_changes_nothing(entered):
    # The 86 of tax and 34.40 of National Insurance are due only to sick pay.
    child = {"employment_income": 12_000, "statutory_sick_pay": 1_000}
    assert net_incomes([{**child, **entered}]) == pytest.approx([12_000], abs=0.01)


@pytest.mark.parametrize(
    "entered",
    [
        {"social_security_income": 2_000},
        {"taxable_social_security_income": 2_000},
        {"taxable_social_security_income": 2_000, "income_tax": 286},
        {"net_income": 14_000},
        {"earned_taxable_income": 1_430},
    ],
)
def test_entering_a_worked_out_amount_of_benefit_changes_nothing(entered):
    child = {"employment_income": 12_000, "esa_contrib_reported": 2_000}
    assert net_incomes([{**child, **entered}]) == pytest.approx([12_000], abs=0.01)


# Children who pay tax on savings, dividends and rent as well as pay.
MIXED_INCOMES = [
    {
        "employment_income": 5_000,
        "savings_interest_income": 14_000,
        "statutory_sick_pay": 1_500,
        "esa_contrib_reported": 3_000,
    },
    {
        "employment_income": 14_000,
        "savings_interest_income": 3_000,
        "statutory_sick_pay": 1_500,
    },
    {
        "employment_income": 11_000,
        "dividend_income": 4_000,
        "esa_contrib_reported": 3_000,
    },
    {
        "employment_income": 6_000,
        "property_income": 9_000,
        "statutory_sick_pay": 2_000,
    },
    {"savings_interest_income": 20_000, "esa_contrib_reported": 4_000},
]


@pytest.fixture(scope="module")
def mixed_incomes():
    return simulate(MIXED_INCOMES)


@pytest.mark.parametrize("amount", AMOUNTS_IN_BETWEEN)
def test_entering_any_amount_in_between_changes_nothing(amount, mixed_incomes):
    # Tax on the first is 20% of £19,000 less the £12,570 allowance, £5,000 at
    # the starting rate and £1,000 of savings allowance: £86. The second pays
    # 20% and 8% of £1,430 of pay. The interest is within the starting rate and
    # the savings allowance. The third pays 10.75% of £2,430 less the £500
    # dividend allowance, the fourth 20% of £2,430, and the last 20% of £1,430.
    by_hand = [18_914, 16_599.60, 14_792.525, 14_514, 19_714]
    entered = simulate(MIXED_INCOMES)
    entered.set_input(amount, 2026, mixed_incomes.calculate(amount, 2026))
    result = entered.calculate("student_support_child_net_income", 2026)[1::2]
    assert result == pytest.approx(by_hand, abs=0.01)


def test_charges_that_are_not_tax_on_income_do_not_come_off():
    child = {"employment_income": 12_000, "personal_pension_contributions_tax": 800}
    assert net_incomes([child]) == pytest.approx([12_000], abs=0.01)


def test_national_insurance_on_pay_given_up_for_a_pension_does_not_come_off():
    # From 2029-30 it is due on the part above 2,000. The child never gets that
    # pay, so it is not income.
    child = {"employment_income": 20_000}
    sacrifice = {"pension_contributions_via_salary_sacrifice": 5_000}
    without, with_sacrifice = net_incomes([child, {**child, **sacrifice}], 2029)
    assert with_sacrifice == pytest.approx(without, abs=0.01)
