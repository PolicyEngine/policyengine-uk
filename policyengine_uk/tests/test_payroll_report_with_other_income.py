"""Other income leaves a payroll tax report in place for the pay it covers.

HB Regs 2006 reg 36(3)(a) deducts the income tax deducted from the earnings.
Schedule 5 paragraph 1 disregards the tax on other income the council counts.
Income Support has the same two rules (IS Regs 1987 reg 36(3)(a), Sch 9 para 1).
The other income bears the tax due on it and the pay together, less the report. It
bears no less than its tax without the pay, and no more than it adds on top.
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


def amount(simulation, variable, year=YEAR):
    return float(simulation.calculate(variable, year)[0])


def council_tenant(*, region="LONDON", year=YEAR, benunit=None, **inputs):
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
        year=year,
        benunit={"would_claim_uc": False, **(benunit or {})},
    )
    family["households"]["household"].update(
        region={year: region},
        tenure_type={year: "RENT_FROM_COUNCIL"},
        rent={year: 10_400},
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
def test_a_low_report_changes_only_the_tax_on_pay(variable, pension):
    income = {
        report: amount(
            council_tenant(private_pension_income=pension, **{INPUT: report}), variable
        )
        for report in (-1, ESTIMATE, REPORT)
    }
    # Net pay covers the whole £260 disregard, so a report equal to the £1,000
    # due on the pay alone changes nothing. £200 less tax on the pay adds £200
    # to income, with any of these pensions, even one taxed at 40%.
    assert income[ESTIMATE] == pytest.approx(income[-1], abs=0.04)
    assert income[REPORT] - income[ESTIMATE] == pytest.approx(200, abs=0.04)


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "report,income",
    [
        # £1,136 is due on £250 of pay and an £18,000 pension. Without a report
        # the pay bears its share, 250 / 18,250 of the tax, £15.56. The
        # disregard is the £234.44 left: 18,250 - 1,136 - 234.44.
        (-1, 16_879.56),
        # No tax is due on the pay alone. A report of nil says that the pay bore
        # none, so the disregard is all £250: 18,250 - 1,136 - 250.
        (0, 16_864),
    ],
    ids=["no_report", "nil"],
)
def test_a_report_moves_a_disregard_that_net_pay_limits(variable, report, income):
    sim = council_tenant(
        employment_income=250,
        weekly_hours=0.4,
        private_pension_income=18_000,
        **{INPUT: report},
    )
    assert amount(sim, variable) == pytest.approx(income, abs=0.04)


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "odd_jobs,income",
    [
        # Neither test counts the £2,000 from the trust, so the £400 of tax on
        # it does not come off: 17,570 - 800 - 400 - 260.
        (0, 16_110),
        # The trading allowance comes off the £1,500 of odd-job income that is
        # left, so £100 is due on it: 19,070 - 800 - 100 - 400 - 260.
        (1_500, 17_510),
    ],
    ids=["trust_only", "and_odd_jobs"],
)
def test_trust_income_left_out_at_working_age_adds_no_tax(variable, odd_jobs, income):
    sim = council_tenant(
        miscellaneous_income=2_000 + odd_jobs,
        income_not_otherwise_charged=odd_jobs,
        part_2_capital_income=2_000,
        part_2_capital_value=9_000,
        **{INPUT: REPORT},
    )
    assert amount(sim, variable) == pytest.approx(income, abs=0.04)


def test_housing_benefit_deducts_no_tax_on_the_scottish_carer_supplement():
    # Sch 5 para 75 disregards the supplement. It is taxable at 19%.
    carer = {
        "region": "SCOTLAND",
        "year": 2026,
        "employment_income": 9_500,
        "weekly_hours": 14,
        "care_hours": 40,
        INPUT: 0,
    }
    paid = council_tenant(**carer)
    unpaid = council_tenant(**carer, scottish_carer_supplement=0)
    # £11.70 x 52.
    assert amount(paid, "scottish_carer_supplement", 2026) == pytest.approx(608.40)
    assert amount(paid, "income_tax", 2026) - amount(
        unpaid, "income_tax", 2026
    ) == pytest.approx(115.60, abs=0.01)
    assert amount(paid, HOUSING_BENEFIT, 2026) == pytest.approx(
        amount(unpaid, HOUSING_BENEFIT, 2026), abs=0.01
    )


# A small job beside a £15,340 pension. The pension provider's code has the
# £12,570 allowance, so £554 is due on the pension alone and £606 on both.
SMALL_JOB = {
    "employment_income": 260,
    "weekly_hours": 0.4,
    "private_pension_income": 15_340,
}


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "report,inputs,income",
    [
        # The employer took 20% of all the pay. The pension bears £606 - £52.
        # The disregard is the £208 of net pay: 15,600 - 606 - 208.
        (52, SMALL_JOB, 14_786),
        # It took £13, so the pension bears £593: 15,600 - 606 - 247.
        (13, SMALL_JOB, 14_747),
        # It took nothing. The pension bears all £606: 15,600 - 606 - 260.
        (0, SMALL_JOB, 14_734),
        # £1,400 is due on £17,570 of pay and a £2,000 pension, £1,000 of it
        # on the pay alone. Class 1 is £400 and the disregard £260. With
        # nothing taken from the pay, the pension bears £400 and no more.
        (0, {"private_pension_income": 2_000}, 18_510),
        # £1,200 taken leaves £200: 19,570 - 1,400 - 400 - 260.
        (1_200, {"private_pension_income": 2_000}, 17_510),
        # £1,600 taken leaves nothing, and the extra £200 still comes off.
        (1_600, {"private_pension_income": 2_000}, 17_310),
        # £10,460 is due with a £40,000 pension, £5,486 of it on the pension
        # alone. With 20% of the pay taken, the pension bears the other £6,946:
        # 57,570 - 10,460 - 400 - 260.
        (3_514, {"private_pension_income": 40_000}, 46_450),
        # With 40% taken, it bears its own £5,486, which is more than is left.
        (7_028, {"private_pension_income": 40_000}, 44_396),
        # Scottish rates: £2,306 at 19% and £724 at 20% is £582.94 on both.
        # £530.94 is due on the pension alone. 15,600 - 582.94 - 208.
        (52, {"region": "SCOTLAND", **SMALL_JOB}, 14_809.06),
        # The provider claims the relief on a personal contribution, so £1,400
        # is still due: 19,570 - 1,400 - 400 - 260 - half of £1,000.
        (
            1_000,
            {"private_pension_income": 2_000, "personal_pension_contributions": 1_000},
            17_010,
        ),
        # Half of £1,800 leaves £140 of the £1,040 pay, so only £140 of the
        # £208 taken comes off it. £494 is due on both. The pension bears
        # £494 - £208 = £286, not £494 - £140: 15,040 - 140 - 286 - 900.
        (
            208,
            {
                "employment_income": 1_040,
                "weekly_hours": 1.5,
                "private_pension_income": 14_000,
                "personal_pension_contributions": 1_800,
            },
            13_714,
        ),
    ],
    ids=[
        "pension_has_the_allowance",
        "small_job_taxed_too_little",
        "small_job_untaxed",
        "nil_report",
        "report_above_the_estimate",
        "report_above_all_the_tax_due",
        "basic_rate_code_beside_a_higher_rate_pension",
        "higher_rate_code_beside_a_higher_rate_pension",
        "scottish_rates",
        "personal_pension_contribution",
        "report_above_the_pay_left",
    ],
)
def test_other_income_bears_the_tax_the_report_leaves(variable, report, inputs, income):
    sim = council_tenant(**inputs, **{INPUT: report})
    assert amount(sim, variable) == pytest.approx(income, abs=0.04)


def test_housing_benefit_deducts_the_tax_on_a_small_job_and_a_pension_once():
    sim = council_tenant(**SMALL_JOB, **{INPUT: 52})
    assert amount(sim, "housing_benefit_eligible")
    assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(208, abs=0.01)
    # 10,400 - 65% x (14,786 - 4,706).
    assert amount(sim, "housing_benefit") == pytest.approx(3_848, abs=0.01)


@pytest.mark.parametrize("report", [1_000, 3_300.48])
def test_tax_on_a_state_pension_comes_off_once_at_pension_age(report):
    # £3,300.48 is due on £17,570 of pay and an £11,502.40 State Pension.
    # Nobody deducts tax from a State Pension, so the employer's code can
    # collect it. The deduction is the same whether the report leaves out the
    # £2,300.48 on the pension or takes it in.
    family = situation(
        {
            "worker": {
                "age": 70,
                "employment_income": PAY,
                "weekly_hours": 25,
                "state_pension": 11_502.40,
                INPUT: report,
            }
        },
        benunit={"would_claim_uc": False, "would_claim_pc": False},
    )
    sim = Simulation(situation=family)
    assert amount(sim, "housing_benefit_pension_age_regulations_apply")
    assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(
        PAY - report, abs=0.04
    )
    # No National Insurance is due at 70. The disregard is £260.
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(
        PAY + 11_502.40 - 3_300.48 - 260, abs=0.04
    )


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
def test_each_partner_with_a_report_keeps_their_own_limits(variable):
    # One partner has a £10,000 pension and £3,000 of pay, taxed £600. £86 is
    # due on both, so the pension bears nothing more. The other has a £2,000
    # pension and £17,570 of pay, taxed £800. That pension adds £400.
    # Nobody can gain from the Marriage Allowance, because both use all their
    # own allowance. Leaving out the pensions to find the limits must not let
    # the first transfer £1,260 of allowance, worth £252 to the other.
    family = situation(
        {
            "pensioner": {
                "age": 60,
                "employment_income": 3_000,
                "weekly_hours": 5,
                "private_pension_income": 10_000,
                INPUT: 600,
            },
            "worker": {
                "age": 60,
                "employment_income": PAY,
                "weekly_hours": 25,
                "private_pension_income": 2_000,
                INPUT: REPORT,
            },
        },
        benunit={"would_claim_uc": False, "is_married": True},
    )
    sim = Simulation(situation=family)
    assert sim.calculate("is_claimant_or_partner", YEAR).all()
    # 32,570 less 600 + 800 + 400 of tax, £400 of Class 1 and £10 a week.
    assert amount(sim, variable) == pytest.approx(
        32_570 - 1_800 - CLASS_1 - 520, abs=0.04
    )


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "worker,partner_pension,income",
    [
        # No tax is due on £12,000 of pay, and none was taken. £286 is due with
        # the £2,000 pension, so the pension bears it all. The partner's
        # £14,000 pension bears £286. 28,000 - 286 - 286 - £10 a week. On the
        # pay alone the worker would gain by giving up £1,260 of allowance.
        # The £138 of tax that would cost must not lower the limit to £148.
        (
            {
                "employment_income": 12_000,
                "weekly_hours": 20,
                "private_pension_income": 2_000,
                INPUT: 0,
            },
            14_000,
            26_908,
        ),
        # £5,486 is due on a £40,000 pension alone, and 40% was taken from the
        # pay. The worker pays 40% tax, so the partner can't transfer any
        # allowance. The £252 it would save on the pension alone must not
        # lower the £5,486. 57,570 - 7,028 - 5,486 - 400 - 520.
        (
            {
                "employment_income": PAY,
                "weekly_hours": 25,
                "private_pension_income": 40_000,
                INPUT: 7_028,
            },
            0,
            44_136,
        ),
    ],
    ids=["would_give", "would_receive"],
)
def test_limits_do_not_change_the_marriage_allowance_election(
    variable, worker, partner_pension, income
):
    family = situation(
        {
            "worker": {"age": 60, **worker},
            "partner": {"age": 60, "private_pension_income": partner_pension},
        },
        benunit={"would_claim_uc": False, "is_married": True},
    )
    sim = Simulation(situation=family)
    assert not sim.calculate("makes_marriage_allowance_election", YEAR).any()
    assert amount(sim, variable) == pytest.approx(income, abs=0.04)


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


@pytest.mark.parametrize(
    "profit,receipts,interest,counted,income,award",
    [
        # The council counts £1,000 of rent from the trust and leaves out
        # another £1,000. The property allowance covers the counted rent, so no
        # tax is due on it: 18,570 - 800 - 260. The award is £10,400 less 65%
        # of income above £235.20 a week (£12,230.40).
        (2_000, 2_000, 0, 1_000, 17_510, 6_968.26),
        # It counts half of £3,000 of profit from £4,000 of rent. The allowance
        # replaces the £500 of expenses on the £2,000 of rent in that half, so
        # £1,000 is taxed: 19,070 - 800 - 200 - 260.
        (3_000, 4_000, 0, 1_500, 17_810, 6_773.26),
        # With £300 of mortgage interest, the allowance is still the better
        # choice for £2,000 of profit from £2,400 of rent: £1,400 is taxed
        # £280, against £400 - £60. It rules out the relief for the interest.
        # On all the rent the relief is better. 19,570 - 800 - 280 - 260.
        (4_000, 4_800, 300, 2_000, 18_230, 6_500.26),
    ],
    ids=["within_the_allowance", "above_the_allowance", "with_mortgage_interest"],
)
def test_rent_left_out_does_not_use_up_the_property_allowance(
    profit, receipts, interest, counted, income, award
):
    sim = council_tenant(
        benunit={"would_claim_pc": False},
        age=70,
        property_income=profit,
        property_rental_income=receipts,
        property_finance_costs=interest,
        part_2_capital_income=counted,
        part_2_capital_value=12_000,
        **{INPUT: REPORT},
    )
    assert amount(sim, "housing_benefit_pension_age_regulations_apply")
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(income, abs=0.04)
    assert amount(sim, "housing_benefit") == pytest.approx(award, abs=0.04)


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
