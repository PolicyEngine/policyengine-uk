"""Qualifying investment gifts under ITA 2007 ss. 23, 25, 58 and 431."""

from functools import partial
from random import Random

import pytest

from policyengine_uk import Simulation


@pytest.fixture(scope="module")
def household():
    template = Simulation(situation={"people": {"adult": {"age": {2026: 40}}}})
    return partial(_household, template)


def _household(template, salary, gift, region="LONDON", *, child=False, **inputs):
    adult = {
        "age": 40,
        "employment_income": salary,
        "charitable_investment_gifts": gift,
        **inputs,
    }
    people = {"adult": {name: {2026: value} for name, value in adult.items()}}
    family = {}
    if child:
        people["child"] = {"age": {2026: 8}}
        family["child_benefit"] = {2026: 1_200}
    simulation = template.clone(clone_tax_benefit_system=False)
    simulation.build_from_situation(
        {
            "people": people,
            "benunits": {"family": {"members": list(people), **family}},
            "households": {"home": {"members": list(people), "region": {2026: region}}},
        }
    )
    simulation.input_variables = simulation.get_known_variables()
    simulation.calculated_periods = []
    return lambda name: simulation.calculate(name, 2026)[0]


def test_salary_of_110000_and_10000_of_shares(household):
    value = household(110_000, 10_000)
    assert value("income_tax") == pytest.approx(37_700 * 0.20 + 49_730 * 0.40)
    assert value("adjusted_net_income") == 100_000
    assert value("personal_allowance") == 12_570
    assert value("earned_taxable_income") == 87_430
    assert value("tax_free_childcare_meets_income_requirements")
    assert value("extended_childcare_entitlement_meets_income_requirements")


def test_child_benefit_charge_at_lower_limit(household):
    value = household(60_200, 200, child=True)
    assert value("CB_HITC") == 0
    assert value("adjusted_net_income") == 60_000


def test_scottish_advanced_rate(household):
    value = household(110_000, 10_000, "SCOTLAND")
    # Both ends of the restored £5,000 fall in the 45% band.
    tapered = household(110_000, 10_000, "SCOTLAND", personal_allowance=7_570)
    assert tapered("income_tax") - value("income_tax") == pytest.approx(2_250)
    assert value("earned_taxable_income") == 87_430


def test_gift_limited_to_available_income_before_gift_aid(household):
    assert household(5_000, 6_000)("adjusted_net_income") == 0
    assert household(5_000, 6_000, gift_aid=80)("adjusted_net_income") == -100
    value = household(5_000, 6_000, employee_pension_contributions=500)
    assert value("adjusted_net_income") == 0


def test_supplied_adjusted_income_already_reflects_gift(household):
    value = household(110_000, 10_000, adjusted_net_income=98_000)
    assert value("adjusted_net_income") == 98_000
    assert value("net_income") == 108_000
    assert value("earned_taxable_income") == 85_430


def test_uncategorised_deductions_still_only_reduce_taxable_income(household):
    value = household(90_000, 5_000, other_deductions=1_000)
    assert value("adjusted_net_income") == 85_000
    assert value("earned_taxable_income") == 71_430


def test_untapered_taxpayers_deduct_gift_once(household):
    draws = Random(3533)
    for region in ("LONDON", "SCOTLAND"):
        for _ in range(10):
            salary = draws.randint(1, 100_000)
            gift = draws.randint(0, salary)
            value = household(salary, gift, region)
            assert value("earned_taxable_income") == max(0, salary - gift - 12_570)


@pytest.mark.parametrize("gift", [4_999, 5_000, 5_001, 60_000])
def test_supplied_income_restores_only_available_gift(household, gift):
    value = household(
        5_000,
        gift,
        adjusted_net_income=max(0, 5_000 - gift),
        student_loan_plan="PLAN_5",
    )
    assert value("student_loan_repayment") == 0
    assert value("net_income") == 5_000
    assert value("earned_taxable_income") == 0


def test_zero_supplied_income_without_known_earnings(household):
    assert household(0, 60_000, adjusted_net_income=0)("net_income") == 0


def test_employee_relief_uses_income_before_gift(household):
    value = household(
        5_000, 60_000, adjusted_net_income=0, employee_pension_contributions=500
    )
    assert value("net_income") == 5_000


@pytest.mark.parametrize(
    "gift, child_income, opt_out, charge",
    [(20_000, 79_000, False, 0), (0, 90_000, False, 1_200), (20_000, 90_000, True, 0)],
)
def test_child_income_excluded_from_charge_and_opt_out(
    gift, child_income, opt_out, charge
):
    people = {
        "parent": {
            "age": {2026: 40},
            "employment_income": {2026: 80_000},
            "charitable_investment_gifts": {2026: gift},
        },
        "partner": {"age": {2026: 39}},
        "child": {"age": {2026: 10}, "employment_income": {2026: child_income}},
    }
    family = {"members": list(people)}
    if opt_out:
        family.update(
            child_benefit_entitlement={2026: 1_200},
            would_claim_child_benefit={2026: True},
            child_benefit_opts_out={2026: True},
        )
    else:
        family["child_benefit"] = {2026: 1_200}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )
    assert simulation.calculate("child_benefit", 2026)[0] == 1_200
    assert simulation.calculate("CB_HITC", 2026).tolist() == [charge, 0, 0]


@pytest.mark.parametrize("supplied", [False, True])
@pytest.mark.parametrize("gift", [-10_000, 0, 10_000])
def test_negative_gift_is_nil(household, supplied, gift):
    relief = max(0, gift)
    ani = 100_000 - relief
    inputs = {"adjusted_net_income": ani} if supplied else {}
    value = household(100_000, gift, **inputs)
    assert value("adjusted_net_income") == ani
    assert value("personal_allowance") == 12_570
    assert value("net_income") == 100_000
    assert value("allowances") == 12_570 + relief
    assert value("income_tax") == pytest.approx(27_432 - 0.4 * relief)
