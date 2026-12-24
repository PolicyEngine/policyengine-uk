"""Other income leaves a payroll tax report in place for the pay it covers.

HB Regs 2006 reg 36(3)(a) deducts the income tax deducted from the earnings.
Schedule 5 paragraph 1 disregards the tax on other income the council counts.
Income Support has the same two rules (IS Regs 1987 reg 36(3)(a), Sch 9 para 1).
"""

import pytest
from test_uc_employment_expenses import situation

from policyengine_uk import Simulation

YEAR = 2024
# £5,000 above the 2024-25 thresholds: £1,000 income tax and £400 Class 1.
PAY = 17_570
ESTIMATE = 1_000
CLASS_1 = 400
REPORT = 800
INPUT = "employment_income_tax_paid"
HOUSING_BENEFIT = "housing_benefit_applicable_income"
INCOME_SUPPORT = "income_support_applicable_income"


def amount(simulation, variable):
    return float(simulation.calculate(variable, YEAR)[0])


def council_tenant(**inputs):
    """A single tenant with a continuing Housing Benefit claim.

    The council lets the home at an affordable rent of £200 a week.
    """
    family = situation(
        {
            "worker": {
                "age": 60,
                "employment_income": PAY,
                "weekly_hours": 25,
                "housing_benefit_reported": 3_000,
                **inputs,
            }
        },
        benunit={"would_claim_uc": False},
    )
    family["households"]["household"].update(
        tenure_type={YEAR: "RENT_FROM_COUNCIL"}, rent={YEAR: 10_400}
    )
    return Simulation(situation=family)


@pytest.mark.parametrize(
    "other,income,award",
    [
        # £17,570 less £800 tax, £400 Class 1 and the £260 disregard. The
        # award is £10,400 less 65% of income above £90.50 a week (£4,706).
        ({}, 16_110, 2_987.40),
        # The council does not count interest or dividends as income. No tax is
        # due on £1 of interest. £17.50 is due on £700 of dividends, 8.75% of
        # the £200 above the allowance, but it is not tax on counted income.
        # The shares are worth less than £6,000, so they add no income either.
        ({"savings_interest_income": 1}, 16_110, 2_987.40),
        ({"dividend_income": 700}, 16_110, 2_987.40),
        # The council counts the £2,000 pension less the £400 tax on it.
        ({"private_pension_income": 2_000}, 17_710, 1_947.40),
        # It counts £1,001 of odd-job income less 20p. The trading allowance
        # leaves £1 of it to tax.
        (
            {"miscellaneous_income": 1_001, "income_not_otherwise_charged": 1_001},
            17_110.80,
            2_336.88,
        ),
    ],
    ids=["pay_only", "interest", "dividends", "pension", "odd_jobs"],
)
def test_other_income_keeps_the_payroll_report_in_housing_benefit(other, income, award):
    sim = council_tenant(**other, **{INPUT: REPORT})
    assert amount(sim, "housing_benefit_eligible")
    assert not amount(sim, "housing_benefit_on_passporting_benefit")
    assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(
        PAY - REPORT - CLASS_1, abs=0.01
    )
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(income, abs=0.01)
    assert amount(sim, "housing_benefit") == pytest.approx(award, abs=0.01)


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize("pension", [0, 1, 2_000, 40_000])
def test_only_the_tax_on_pay_depends_on_the_report(variable, pension):
    income = {
        report: amount(
            council_tenant(private_pension_income=pension, **{INPUT: report}), variable
        )
        for report in (-1, ESTIMATE, REPORT)
    }
    # A report equal to the £1,000 estimate changes nothing. £200 less tax on
    # the pay adds £200 to income, with any pension, even one taxed at 40%.
    assert income[ESTIMATE] == pytest.approx(income[-1], abs=0.04)
    assert income[REPORT] - income[ESTIMATE] == pytest.approx(200, abs=0.04)


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "flat",
    [
        {},
        # The mortgage interest on a flat let elsewhere equals its profit. The
        # 20% reduction for it comes off the tax on the flat, which neither
        # test counts, and not the tax on the sub-tenant's rent.
        {"property_income": 10_000, "property_finance_costs": 10_000},
    ],
    ids=["home_only", "and_a_mortgaged_flat"],
)
def test_sub_tenants_rent_adds_only_the_tax_on_the_rent(variable, flat):
    # £8,500 from a sub-tenant is £1,000 above the rent-a-room limit, taxed at
    # 20%. The test counts it less £20 a week.
    alone = council_tenant(**flat, **{INPUT: REPORT})
    letting = council_tenant(sublet_income=8_500, **flat, **{INPUT: REPORT})
    assert amount(letting, "taxable_rent_a_room_income") == 1_000
    assert amount(letting, variable) - amount(alone, variable) == pytest.approx(
        8_500 - 20 * 52 - 200, abs=0.04
    )


def test_rent_from_a_resident_son_adds_no_tax_to_the_report():
    # Sch 5 para 21 disregards the son's payments, so the council does not
    # deduct the £580 of tax on the £2,900 above the rent-a-room limit.
    family = {
        "people": {
            "parent": {
                "age": {YEAR: 60},
                "is_household_head": {YEAR: True},
                "employment_income": {YEAR: PAY},
                "weekly_hours": {YEAR: 25},
                INPUT: {YEAR: REPORT},
            },
            "son": {
                "age": {YEAR: 30},
                "rent_paid_as_lodger": {YEAR: 10_400},
                "householder_relationship": {YEAR: "CLOSE_RELATIVE"},
                "householder_rent_agreement_type": {YEAR: "COMMERCIAL"},
            },
        },
        "benunits": {
            "parent_family": {"members": ["parent"], "would_claim_uc": {YEAR: False}},
            "son_family": {"members": ["son"], "would_claim_uc": {YEAR: False}},
        },
        "households": {
            "home": {
                "members": ["parent", "son"],
                "region": {YEAR: "SOUTH_EAST"},
                "local_authority": {YEAR: "OXFORD"},
            }
        },
    }
    sim = Simulation(situation=family)
    assert amount(sim, "income_tax") == pytest.approx(ESTIMATE + 580, abs=0.04)
    assert amount(sim, "housing_benefit_home_letting_income") == 0
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(16_110, abs=0.04)


@pytest.mark.parametrize(
    "trust,change",
    [
        # At £9,000 of capital the council leaves out the £5,000 in the private
        # pension, so it does not deduct the £1,000 of tax on it.
        (
            {
                "private_pension_income": 25_000,
                "part_2_capital_income_in_private_pension": 5_000,
                "part_2_capital_value": 9_000,
            },
            -5_000 + 1_000,
        ),
        # At £12,000 it counts the £5,000 of interest and deducts the tax on
        # it, 20% of the £4,000 above the savings allowance.
        (
            {
                "private_pension_income": 20_000,
                "savings_interest_income": 5_000,
                "part_2_capital_value": 12_000,
            },
            5_000 - 800,
        ),
    ],
    ids=["left_out", "counted"],
)
def test_trust_income_moves_only_its_own_tax_at_pension_age(trust, change):
    # HB (SPC) Regs 2006 reg 33(12) and Sch 5 paras 22 and 24.
    incomes = []
    for tagged in (False, True):
        inputs = {"age": 70, "employment_income": 20_000, INPUT: 1_200, **trust}
        if tagged:
            inputs["part_2_capital_income"] = 5_000
        else:
            inputs.pop("part_2_capital_income_in_private_pension", None)
        family = situation(
            {"worker": inputs},
            benunit={"would_claim_uc": False, "would_claim_pc": False},
        )
        sim = Simulation(situation=family)
        assert amount(sim, "housing_benefit_pension_age_regulations_apply")
        assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(
            20_000 - 1_200, abs=0.04
        )
        incomes.append(amount(sim, HOUSING_BENEFIT))
    assert incomes[1] - incomes[0] == pytest.approx(change, abs=0.04)


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
def test_child_benefit_charge_does_not_remove_the_report(variable):
    # The charge recovers Child Benefit, which neither test counts. It is not
    # tax deducted from the pay or tax on counted income.
    incomes = []
    for claims in (False, True):
        family = situation(
            {
                "parent": {"age": 40, "employment_income": 62_000, INPUT: 12_000},
                "child": {"age": 5},
            },
            benunit={"would_claim_uc": False, "would_claim_child_benefit": claims},
        )
        sim = Simulation(situation=family)
        assert (amount(sim, "CB_HITC") > 0) == claims
        incomes.append(amount(sim, variable))
    assert incomes[0] == pytest.approx(incomes[1], abs=0.04)
