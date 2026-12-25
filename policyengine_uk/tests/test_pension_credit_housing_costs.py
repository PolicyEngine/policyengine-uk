import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def leaseholder(cost=None, income=200):
    family = {"members": ["owner"], "claims_all_entitled_benefits": {2026: True}}
    if income != 200:  # The higher-income case specifies net income directly.
        family["pension_credit_income"] = {2026: income * 52}
    if cost is not None:
        family["pension_credit_eligible_housing_costs"] = {2026: cost * 52}
    return Simulation(
        situation={
            "people": {
                "owner": {"age": {2026: 90}, "state_pension": {2026: income * 52}}
            },
            "benunits": {"family": family},
            "households": {
                "flat": {"members": ["owner"], "tenure_type": {2026: "OWNED_OUTRIGHT"}}
            },
        }
    )


def test_leaseholder_with_service_charge_2026():
    for cost, award in [(None, 38), (20, 58)]:
        sim = leaseholder(cost)
        assert sim.calculate("guarantee_credit", 2026)[0] / 52 == pytest.approx(award)
        assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(award)
        assert sim.calculate("savings_credit", 2026)[0] == 0
        assert sim.calculate("in_receipt_of_guarantee_credit", 2026)[0]
        assert sim.calculate("housing_benefit_applicable_income", 2026)[0] == 0
        assert sim.calculate("council_tax_reduction_applicable_income", 2026)[0] == 0


def test_savings_credit_and_passport_at_income_above_standard_guarantee():
    # £248 is £10 above the old guarantee. The £20 addition removes
    # the 40% taper on those £10. The maximum still uses £238.
    maximum = 0.60 * (238 - 208.07)
    for cost, guarantee, savings in [(None, 0, maximum - 4), (20, 10, maximum)]:
        sim = leaseholder(cost, income=248)
        assert sim.calculate("savings_credit", 2026)[0] / 52 == pytest.approx(savings)
        assert sim.calculate("pension_credit", 2026)[0] / 52 == pytest.approx(
            guarantee + savings
        )
        assert sim.calculate("in_receipt_of_savings_credit_only", 2026)[0] == (
            guarantee == 0
        )
        assert (
            sim.calculate("council_tax_reduction_applicable_income", 2026)[0] == 0
        ) == (guarantee > 0)
        assert (sim.calculate("housing_benefit_applicable_income", 2026)[0] == 0) == (
            guarantee > 0
        )


def test_no_automatic_addition_for_other_housing_payments():
    sim = leaseholder()
    for name in ("housing_service_charges", "mortgage_interest_repayment", "rent"):
        sim.set_input(name, 2026, [20 * 52])
    assert sim.calculate("housing_costs_minimum_guarantee_addition", 2026)[0] == 0


@pytest.mark.parametrize(
    "cost, hours, earnings, partner, owner_inputs, adult_inputs, deduction",
    [
        (20, 0, 0, None, {}, {}, 20),  # Floor at nil.
        (150, 15, 610, None, {}, {}, 20.40),
        (150, 16, 191.99, None, {}, {}, 20.40),
        (150, 16, 192, None, {}, {}, 46.85),
        (150, 35, 279, None, {}, {}, 64.35),
        (150, 35, 365, None, {}, {}, 105.20),
        (150, 35, 485, None, {}, {}, 119.85),
        (150, 35, 605, None, {}, {}, 131.45),
        (150, 16, 190, 100, {}, {}, 64.35),  # One joint income band.
        (150, 0, 0, None, {"attendance_allowance": 1000}, {}, 0),
        (150, 0, 0, None, {"housing_benefit_reported": 500}, {}, 0),
        (150, 0, 0, None, {}, {"is_in_full_time_education": True}, 0),
        (150, 0, 0, None, {}, {"age": 17}, 0),
        (150, 0, 0, None, {}, {"age": 70, "pension_credit_reported": 520}, 0),
        (150, 0, 0, None, {}, {"age": 24, "universal_credit_reported": 520}, 0),
    ],
)
def test_non_dependant(
    cost, hours, earnings, partner, owner_inputs, adult_inputs, deduction
):
    people = {
        "owner": {"age": 90, "is_household_head": True, **owner_inputs},
        "adult": {
            "age": 35,
            "weekly_hours": hours,
            "employment_income": earnings * 52,
            **adult_inputs,
        },
    }
    if partner is not None:
        people["partner"] = {"age": 34, "employment_income": partner * 52}
    sim = Simulation(
        situation={
            "people": {
                name: {k: {2026: v} for k, v in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": ["owner"],
                    "pension_credit_eligible_housing_costs": {2026: cost * 52},
                },
                "other": {"members": list(people)[1:]},
            },
            "households": {
                "flat": {
                    "members": list(people),
                    "tenure_type": {2026: "OWNED_OUTRIGHT"},
                }
            },
        }
    )
    result = sim.calculate("housing_costs_minimum_guarantee_addition", 2026)
    assert result / 52 == pytest.approx([cost - deduction, 0], abs=0.001)


def test_annual_non_dependant_rates():
    # Schedule II paragraph 14(1)-(2), 15 April of each year. Check the
    # minimum and both sides of the top threshold, including the 2021 freeze.
    rates = [
        (2015, 14.55, 408, 85.45, 93.80),
        (2016, 14.65, 420, 86.10, 94.50),
        (2017, 14.80, 430, 86.95, 95.45),
        (2018, 15.25, 439, 89.55, 98.30),
        (2019, 15.60, 451, 91.70, 100.65),
        (2020, 15.85, 469, 93.25, 102.35),
        (2021, 15.95, 469, 93.70, 102.85),
        (2022, 16.45, 484, 96.60, 106.05),
        (2023, 18.10, 511, 106.35, 116.75),
        (2024, 19.30, 554, 113.50, 124.55),
        (2025, 19.65, 577, 115.45, 126.65),
        (2026, 20.40, 605, 119.85, 131.45),
    ]
    parameters = leaseholder().tax_benefit_system.parameters
    for year, low, threshold, below, high in rates:
        scale = parameters(
            year
        ).gov.dwp.pension_credit.guarantee_credit.non_dependant_deduction.amount
        incomes = np.array([0, threshold - 0.01, threshold])
        assert scale.calc(incomes) == pytest.approx([low, below, high])


def test_joint_occupiers_split_each_deduction_by_housing_costs():
    # Paragraph 14(5). Each £20.40 deduction is split 1:3.
    owners = {"alice": 25, "bob": 75}
    people = {"alice": 90, "bob": 83, "eve": 41, "tom": 32}
    families = {
        name: {
            "members": [name],
            "pension_credit_eligible_housing_costs": {2026: cost * 52},
        }
        for name, cost in owners.items()
    }
    families.update({name: {"members": [name]} for name in ("eve", "tom")})
    sim = Simulation(
        situation={
            "people": {name: {"age": {2026: age}} for name, age in people.items()},
            "benunits": families,
            "households": {
                "flat": {
                    "members": list(people),
                    "tenure_type": {2026: "OWNED_OUTRIGHT"},
                }
            },
        }
    )
    result = sim.calculate("housing_costs_minimum_guarantee_addition", 2026)
    assert result / 52 == pytest.approx([25 - 2 * 5.10, 75 - 2 * 15.30, 0, 0])
