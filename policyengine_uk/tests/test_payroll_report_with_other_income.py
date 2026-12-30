"""Other income leaves a payroll tax report in place for the pay it covers.

HB Regs 2006 reg 36(3)(a) deducts the income tax deducted from the earnings.
Schedule 5 paragraph 1 disregards the tax on other income the council counts.
Income Support has the same two rules (IS Regs 1987 reg 36(3)(a), Sch 9 para 1).
The other income bears the tax due on it and the pay together, less the report. It
bears no less than its tax without the pay, and no more than it adds on top.
"""

import numpy as np
import pytest
from test_uc_employment_expenses import situation

from policyengine_uk import Simulation
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income import (
    _net_earnings,
)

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
        # The provider claims 20% of a £2,000 personal contribution. The
        # contribution also raises the £50,270 limit by £2,000, so the pension
        # above it bears £400 and not £800 (FA 2004 s. 192(4)):
        # 52,270 - 7,540 - 400 - 3,016 of Class 1 - 260 - half of £2,000.
        (
            7_540,
            {
                "employment_income": 50_270,
                "private_pension_income": 2_000,
                "personal_pension_contributions": 2_000,
            },
            40_054,
        ),
        # Without the pay, a £10,000 contribution gets relief on £3,600
        # (s. 191(7)). £47,430 of the pension is taxable, £41,300 of it at 20%:
        # £10,712. That is more than the £16,460 due on both less the £7,028
        # taken. 77,570 - 7,028 - 10,712 - 400 - 260 - 5,000.
        (
            7_028,
            {
                "private_pension_income": 60_000,
                "personal_pension_contributions": 10_000,
            },
            54_170,
        ),
        # The contribution takes adjusted net income from £110,000 to £100,000,
        # so the whole allowance is left (ITA 2007 ss. 35 and 58). £47,700 is
        # taxed at 20% and £49,730 at 40%: £29,432, of which the pension bears
        # £25,432. 110,000 - 29,432 - 594.40 - 260 - 5,000.
        (
            4_000,
            {
                "employment_income": 20_000,
                "private_pension_income": 90_000,
                "personal_pension_contributions": 10_000,
            },
            74_713.60,
        ),
        # In Scotland £5,000 raises the limits above the basic rate (s. 192(4A)):
        # £2,306 at 19%, £16,685 at 20% and £16,009 at 21% is £7,137.03.
        # 47,570 - 7,137.03 - 400 - 260 - 2,500.
        (
            1_000,
            {
                "region": "SCOTLAND",
                "private_pension_income": 30_000,
                "personal_pension_contributions": 5_000,
            },
            37_272.97,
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
        "personal_contribution_across_the_basic_rate_limit",
        "relief_without_the_pay",
        "personal_contribution_restores_the_allowance",
        "personal_contribution_in_scotland",
    ],
)
def test_other_income_bears_the_tax_the_report_leaves(variable, report, inputs, income):
    sim = council_tenant(**inputs, **{INPUT: report})
    assert amount(sim, variable) == pytest.approx(income, abs=0.04)


@pytest.mark.parametrize(
    "year,inputs",
    [
        # £17,430 of the pay and pension is taxable, and the dividends reach
        # £57,430. They are above the £37,700 limit but have their own rates.
        (
            2024,
            {
                "age": 70,
                "employment_income": 10_000,
                "private_pension_income": 20_000,
                "dividend_income": 40_000,
                "part_2_capital_income": 40_000,
                "part_2_capital_value": 12_000,
            },
        ),
        # From 2027-28 so does a lodger's rent. £27,430 of the pay and pension
        # is taxable, and the rent above the £7,500 limit reaches £42,430.
        (
            2027,
            {
                "employment_income": 20_000,
                "private_pension_income": 20_000,
                "sublet_income": 22_500,
            },
        ),
    ],
    ids=["dividends", "lodger_from_2027"],
)
def test_a_contribution_raises_no_limit_for_income_with_its_own_rates(year, inputs):
    # FA 2004 s. 192(4) raises the limits only where the higher or additional
    # rate itself is due, so the contribution takes off half of itself alone.
    income = [
        amount(
            council_tenant(
                year=year,
                benunit={"would_claim_pc": False},
                personal_pension_contributions=contribution,
                **inputs,
                **{INPUT: 2_000},
            ),
            HOUSING_BENEFIT,
            year,
        )
        for contribution in (0, 2_000)
    ]
    assert income[0] - income[1] == pytest.approx(1_000, abs=0.04)


def test_housing_benefit_deducts_the_tax_on_a_small_job_and_a_pension_once():
    sim = council_tenant(**SMALL_JOB, **{INPUT: 52})
    assert amount(sim, "housing_benefit_eligible")
    assert amount(sim, "housing_benefit_net_earnings") == pytest.approx(208, abs=0.01)
    # 10,400 - 65% x (14,786 - 4,706).
    assert amount(sim, "housing_benefit") == pytest.approx(3_848, abs=0.01)


@pytest.mark.parametrize("report", [1_000, 3_300.48])
def test_tax_on_a_state_pension_comes_off_once_at_pension_age(report):
    # £3,300.48 is due on £17,570 of pay and an £11,502.40 State Pension.
    # An employer's code can collect the tax on a State Pension. The input asks
    # for the tax on the pay alone, £1,000. If someone enters all £3,300.48 by
    # mistake, the pension bears nothing more, so the deduction is the same.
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
    "flat,tax",
    [
        ({}, 200),
        # The mortgage interest on a flat let elsewhere equals its profit. The
        # 20% reduction for it comes off the tax on the flat, which neither
        # test counts, and not the tax on the sub-tenant's rent.
        ({"property_income": 10_000, "property_finance_costs": 10_000}, 200),
        # £500 of interest above the flat's profit gets relief against the rest
        # of the property business, the sub-tenant's rent: £200 - 20% of £500.
        ({"property_income": 10_000, "property_finance_costs": 10_500}, 100),
    ],
    ids=["home_only", "and_a_mortgaged_flat", "interest_above_the_flats_profit"],
)
def test_sub_tenants_rent_adds_only_the_tax_on_the_rent(variable, flat, tax):
    # £8,500 from a sub-tenant is £1,000 above the rent-a-room limit, taxed at
    # 20%. The test counts it less £20 a week.
    alone = council_tenant(**flat, **{INPUT: REPORT})
    letting = council_tenant(sublet_income=8_500, **flat, **{INPUT: REPORT})
    assert amount(letting, "taxable_rent_a_room_income") == 1_000
    assert amount(letting, variable) - amount(alone, variable) == pytest.approx(
        8_500 - 20 * 52 - tax, abs=0.04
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


def beside_a_pensioner(tenant, pensioner):
    """A council tenant, and a pensioner in a household of their own."""
    family = {"people": {}, "benunits": {}, "households": {}}
    for name, inputs in (("tenant", tenant), ("pensioner", pensioner)):
        if inputs is None:
            continue
        family["people"][name] = {k: {YEAR: v} for k, v in inputs.items()}
        family["benunits"][f"{name}_family"] = {
            "members": [name],
            "would_claim_uc": {YEAR: False},
            "would_claim_pc": {YEAR: False},
        }
        family["households"][f"{name}_home"] = {
            "members": [name],
            "region": {YEAR: "LONDON"},
            "tenure_type": {YEAR: "RENT_FROM_COUNCIL"},
            "rent": {YEAR: 10_400},
        }
    return Simulation(situation=family)


TENANT = {"age": 60, "weekly_hours": 25, "housing_benefit_reported": 3_000}
TRUST_PENSIONER = {
    "age": 70,
    "employment_income": PAY,
    INPUT: REPORT,
    "savings_interest_income": 2_000,
    "part_2_capital_value": 12_000,
}


@pytest.mark.parametrize(
    "tenant,income,award",
    [
        # £8,500 of a sub-tenant's rent is taxed on £1,000, £200, and the
        # £800 of other rent is within the property allowance. The allowance
        # rules out relief for the £500 of mortgage interest. £13,570 less £150
        # and £80 of Class 1, plus £8,500 less £20 a week and £200, less £260.
        (
            {
                "employment_income": 13_570,
                INPUT: 150,
                "sublet_income": 8_500,
                "property_income": 800,
                "property_rental_income": 800,
                "property_finance_costs": 500,
            },
            20_340,
            237.90,
        ),
        # Interest on gilts isn't counted at working age, nor the tax on it.
        (
            {
                "employment_income": PAY,
                INPUT: REPORT,
                "other_investment_income": 3_000,
            },
            16_110,
            2_987.40,
        ),
    ],
    ids=["property_allowance", "gilt_interest"],
)
@pytest.mark.parametrize(
    "counted", [None, 0, 2_000], ids=["alone", "untagged", "trust"]
)
def test_an_unrelated_pensioners_trust_income_changes_nothing(
    tenant, income, award, counted
):
    pensioner = None
    if counted is not None:
        pensioner = {**TRUST_PENSIONER, "part_2_capital_income": counted}
    sim = beside_a_pensioner({**TENANT, **tenant}, pensioner)
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(income, abs=0.04)
    assert amount(sim, "housing_benefit") == pytest.approx(award, abs=0.04)


def test_trust_interest_brings_no_tax_on_other_interest():
    # The council counts £2,000 of interest from the trust and not £3,000 from
    # gilts. £1,000 is above the savings allowance, taxed £200.
    # 17,570 + 2,000 - 800 - 400 of Class 1 (none at 70) - 200 - 260.
    incomes = [
        amount(
            beside_a_pensioner(
                {
                    **TRUST_PENSIONER,
                    "part_2_capital_income": 2_000,
                    "other_investment_income": gilts,
                },
                None,
            ),
            HOUSING_BENEFIT,
        )
        for gilts in (0, 3_000)
    ]
    assert incomes == pytest.approx([18_310, 18_310], abs=0.04)


@pytest.mark.parametrize(
    "contribution,dividends,income",
    [
        # Net income of £110,000 less the £10,000 contribution leaves the whole
        # personal allowance (ITA 2007 s. 58 Step 3), though no limit rises, as
        # nothing is taxed at the higher rate itself (FA 2004 s. 192(4)).
        # Dividends: £500 at nil, £19,770 at 8.75% and £59,730 at 33.75%.
        # 110,000 - 3,486 - 1,729.875 - 20,158.875 - 5,000 - 260.
        (10_000, 80_000, 79_365.25),
        # £2,250 more tax without it: the allowance is £5,000 lower.
        (0, 80_000, 110_000 - 3_486 - 24_138.75 - 260),
        # At £100,000 of net income the contribution changes no allowance.
        # £500 at nil, £19,770 at 8.75% and £49,730 at 33.75%.
        (10_000, 70_000, 100_000 - 3_486 - 1_729.875 - 16_783.875 - 5_000 - 260),
        # £3,600 leaves £106,400 and an allowance of £9,370. £500 at nil,
        # £16,570 at 8.75% and £62,930 at 33.75%, and £640 more tax on the pay
        # than was reported.
        (3_600, 80_000, 110_000 - 3_486 - 640 - 22_688.75 - 1_800 - 260),
    ],
)
def test_a_contribution_lowers_adjusted_net_income_without_raising_a_limit(
    contribution, dividends, income
):
    sim = council_tenant(
        benunit={"would_claim_pc": False},
        age=70,
        employment_income=30_000,
        dividend_income=dividends,
        personal_pension_contributions=contribution,
        part_2_capital_income=dividends,
        part_2_capital_value=12_000,
        **{INPUT: 3_486},
    )
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(income, abs=0.04)


def test_mortgage_relief_is_worked_out_again_without_the_pay():
    # Income is 8,000 + 10,000 of rent + 5,070 of dividends, all counted. The
    # rent and dividends alone use the £12,570 allowance on the rent and £2,570
    # of the dividends. £2,000 is left above the £500 dividend allowance, taxed
    # £175 at 8.75%. No tax is due on the rent, so there is no relief for its
    # mortgage interest, though there is with the pay. 23,070 - 1,600 - 175 -
    # 260. The award is £10,400 less 65% of income above £12,230.40.
    sim = council_tenant(
        benunit={"would_claim_pc": False},
        age=70,
        employment_income=8_000,
        property_income=10_000,
        property_rental_income=12_000,
        property_finance_costs=10_000,
        dividend_income=5_070,
        part_2_capital_income=15_070,
        part_2_capital_value=12_000,
        **{INPUT: 1_600},
    )
    assert amount(sim, "property_finance_costs_relieved") == pytest.approx(5_430)
    assert amount(sim, HOUSING_BENEFIT) == pytest.approx(21_035, abs=0.04)
    assert amount(sim, "housing_benefit") == pytest.approx(4_677.01, abs=0.04)


def test_pension_tax_allowance_is_worked_out_again_without_the_pay():
    # In 2027-28 £106 is due on a £13,100 pension before the £94 allowance.
    # The pension is £63.60 above the full State Pension of £13,036.40, so a
    # third of that comes off the allowance: £72.80 is left, and £33.20 is due.
    # With £1,000 of pay the allowance is nil and £306 is due. The employer took
    # £300, so the pension bears its own £33.20 and not £6 or £106.
    # 14,100 - 300 - 33.20 - 260.
    sim = council_tenant(
        year=2027,
        benunit={"would_claim_pc": False},
        age=70,
        employment_income=1_000,
        weekly_hours=2,
        private_pension_income=13_100,
        **{INPUT: 300},
    )
    assert amount(sim, "pension_tax_allowance", 2027) == 0
    assert amount(sim, HOUSING_BENEFIT, 2027) == pytest.approx(13_506.80, abs=0.04)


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


def couple_with_a_child(first, second, claims=True, **benunit):
    return Simulation(
        situation=situation(
            {
                "first": {"age": 55, **first},
                "second": {"age": 55, **second},
                "child": {"age": 5},
            },
            benunit={
                "would_claim_uc": False,
                "would_claim_child_benefit": claims,
                **benunit,
            },
        )
    )


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
@pytest.mark.parametrize(
    "first,second,without,with_charge",
    [
        # The pay moves the charge to the first partner, whose report holds
        # none of it. The second still pays £15,432 on the £70,000 pension:
        # 152,000 - 22,232 - 15,432 - 3,650.60 of Class 1 - 520.
        (
            {"employment_income": 82_000, INPUT: 22_232},
            {"private_pension_income": 70_000},
            110_165.40,
            110_165.40,
        ),
        # The second partner has no report, and the pay moves the charge to
        # that partner. It is £665 at £70,000. On the pensions alone the first
        # would pay £332 at £65,000. The estimate deducts the £333 between them.
        # 136,000 - 400 - 13,432 - 15,432 - 1,394.40 of Class 1 - 520.
        (
            {
                "employment_income": 1_000,
                "private_pension_income": 65_000,
                INPUT: 400,
            },
            {"employment_income": 30_000, "private_pension_income": 40_000},
            104_821.60,
            104_488.60,
        ),
        # The first partner's pension already brings the charge, so the pay of
        # either partner moves nothing between them.
        (
            {
                "employment_income": 1_000,
                "private_pension_income": 89_000,
                INPUT: 400,
            },
            {"private_pension_income": 20_000},
            # 110,000 - 400 - 23,032 of tax on £89,000 - 1,486 - 520.
            84_562,
            84_562,
        ),
    ],
    ids=["moved_to_the_report", "moved_to_the_estimate", "not_moved"],
)
def test_child_benefit_charge_moves_no_tax_between_partners(
    variable, first, second, without, with_charge
):
    for claims, income in ((False, without), (True, with_charge)):
        sim = couple_with_a_child(first, second, claims)
        assert (sim.calculate("CB_HITC", YEAR).sum() > 0) == claims
        assert amount(sim, variable) == pytest.approx(income, abs=0.04)


def drawn_people(rng, year, pension_age, married):
    """A claimant with a payroll report, and a partner in half the draws."""

    def some(chance, low, high):
        return round(float(rng.uniform(low, high)), 2) if rng.random() < chance else 0

    # Half the draws sit near the limits: the allowance, the basic rate limit
    # and the income at which the allowance is withdrawn.
    scale = rng.choice([15_000, 50_000, 130_000])
    claimant = {
        "age": 70 if pension_age else 50,
        "employment_income": round(float(rng.uniform(1, scale)), 2),
        "private_pension_income": some(0.8, 1, scale),
        "miscellaneous_income": some(0.3, 1, 8_000),
        "sublet_income": some(0.3, 1, 20_000),
        "gift_aid": some(0.3, 1, 5_000),
        "personal_pension_contributions": some(0.4, 1, 20_000),
        "employee_pension_contributions": some(0.3, 1, 6_000),
        "blind_persons_allowance": some(0.1, 2_000, 3_000),
        "payroll_giving": some(0.1, 1, 500),
        "charitable_investment_gifts": some(0.1, 1, 3_000),
        "trading_loss": some(0.2, 1, 20_000),
        "married_couples_allowance": some(0.1, 4_000, 11_000),
        "other_tax_credits": some(0.1, 1, 500),
    }
    if pension_age:
        claimant |= {
            "property_income": some(0.6, 1_001, 30_000),
            "savings_interest_income": some(0.6, 1, 15_000),
            "dividend_income": some(0.6, 1, 30_000),
        }
        claimant["property_finance_costs"] = some(0.8, 1, 15_000) * (
            claimant["property_income"] > 0
        )
        # Trust income is matched to investments only. The rule for relief at
        # source beside dividends has a test of its own.
        claimant["miscellaneous_income"] = 0
        claimant["personal_pension_contributions"] = 0
    elif year >= 2027 and claimant["personal_pension_contributions"]:
        # So has the rule beside a lodger's rent, taxed at its own rates.
        claimant["sublet_income"] = 0
    partner = {
        "age": 70 if pension_age else 50,
        "private_pension_income": some(0.7, 1, 40_000),
    }
    return [claimant, partner] if married else [claimant]


def drawn_simulation(homes, year, country_of, elections=None):
    """One simulation of all the homes, each with one family."""
    people, benunits, households = {}, {}, {}
    for number, home in enumerate(homes):
        names = [f"person_{number}_{place}" for place in range(len(home))]
        for name, inputs in zip(names, home):
            people[name] = {key: {year: value} for key, value in inputs.items()}
        benunits[f"family_{number}"] = {
            "members": names,
            "is_married": {year: len(home) == 2},
            "would_claim_uc": {year: False},
            "would_claim_pc": {year: False},
        }
        households[f"home_{number}"] = {
            "members": names,
            "region": {year: country_of(number)},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: 10_400},
        }
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    if elections is not None:
        sim.set_input("makes_marriage_allowance_election", year, elections)
        sim.set_input("uses_property_allowance", year, np.zeros_like(elections))
    return sim


# Unknown receipts and a profit above £1,000 leave no choice about the property
# allowance, and the trust income is all the rent, interest and dividends.
INVESTMENTS = ("property_income", "savings_interest_income", "dividend_income")


def check_against_separate_runs(year, homes_per_year, pension_age, monkeypatch):
    """Compare the limits with runs of the same people without some income."""
    rng = np.random.default_rng(year)
    homes = [
        drawn_people(rng, year, pension_age, number % 2)
        for number in range(homes_per_year)
    ]
    regions = ["LONDON", "SCOTLAND", "WALES", "SCOTLAND"]

    def country_of(number):
        return regions[number // 2 % 4]

    counted = [
        [
            {
                **person,
                "part_2_capital_income": sum(person.get(i, 0) for i in INVESTMENTS),
                "part_2_capital_value": 12_000,
            }
            if pension_age
            else person
            for person in home
        ]
        for home in homes
    ]
    first = np.array([place == 0 for home in homes for place in range(len(home))])

    def separate_run(keeps_pay, keeps_other, elections):
        """The tax in a household that never had the income left out.

        The provider claims basic rate relief on a personal contribution. The
        taxpayer's part of the relief is worked out like that on a Gift Aid
        gift of the same gross amount, up to the pay or £3,600.
        """
        alone = []
        for home in homes:
            person = dict(home[0])
            if not keeps_pay:
                person["employment_income"] = person["payroll_giving"] = 0
            if not keeps_other:
                for name in (
                    "private_pension_income",
                    "miscellaneous_income",
                    "sublet_income",
                    *INVESTMENTS,
                    "property_finance_costs",
                ):
                    person[name] = 0
            taxed_pay = max(0, person["employment_income"] - person["payroll_giving"])
            workplace = person["employee_pension_contributions"]
            personal = person["personal_pension_contributions"]
            most = max(taxed_pay, min(taxed_pay + personal, 3_600))
            relieved = min(workplace + personal, most) - min(workplace, taxed_pay)
            person["personal_pension_contributions"] = 0
            person["gift_aid"] += 0.8 * relieved
            alone.append([person, *home[1:]])
        sim = drawn_simulation(alone, year, country_of, elections)
        return np.asarray(
            sim.calculate("income_tax_pre_charges", year)
            - sim.calculate("income_tax_reductions", year)
        )[first]

    original = _net_earnings._tax_on_other_counted_income
    found = {}
    for report in (0, 10_000_000):
        # Nothing taken leaves the upper limit, and a great deal the lower one.
        homes_with_report = [
            [{**home[0], INPUT: report}, *home[1:]] for home in counted
        ]
        sim = drawn_simulation(homes_with_report, year, country_of)
        elections = np.asarray(sim.calculate("makes_marriage_allowance_election", year))
        calls = []

        def record(*args):
            tax = original(*args)
            # Housing Benefit reads Income Support, which changes no income.
            if (args[-1] is not None) == pension_age:
                calls.append(tax)
            return tax

        monkeypatch.setattr(_net_earnings, "_tax_on_other_counted_income", record)
        sim.calculate(HOUSING_BENEFIT if pension_age else INCOME_SUPPORT, year)
        found[report] = np.asarray(calls[-1])[first]
    on_both = separate_run(True, True, elections)
    on_pay = separate_run(True, False, elections)
    on_other = separate_run(False, True, elections)
    highest = np.maximum(0, on_both - on_pay)
    for report, limit in ((0, on_both), (10_000_000, on_other)):
        expected = np.minimum(highest, limit)
        wrong = np.flatnonzero(abs(found[report] - expected) > 0.03)
        assert not wrong.size, [
            (found[report][i], expected[i], country_of(i), homes[i]) for i in wrong[:3]
        ]
    return highest, on_other


@pytest.mark.parametrize("variable", [HOUSING_BENEFIT, INCOME_SUPPORT])
def test_a_report_changes_nothing_for_other_families(variable):
    rng = np.random.default_rng(YEAR)
    homes = [drawn_people(rng, YEAR, n % 3 == 0, n % 2) for n in range(40)]
    with_reports = [
        [{**home[0], INPUT: -1 if n % 4 < 2 else 500}, *home[1:]]
        for n, home in enumerate(homes)
    ]
    without = drawn_simulation(homes, YEAR, lambda n: "LONDON")
    beside = drawn_simulation(with_reports, YEAR, lambda n: "LONDON")
    unreported = np.arange(40) % 4 < 2
    np.testing.assert_array_equal(
        np.asarray(beside.calculate(variable, YEAR))[unreported],
        np.asarray(without.calculate(variable, YEAR))[unreported],
    )


def test_counted_trust_income_changes_nothing_for_other_families():
    # Every fourth home has a report beside other income, and none has a trust.
    rng = np.random.default_rng(YEAR + 1)
    homes = [drawn_people(rng, YEAR, n % 3 == 0, n % 2) for n in range(40)]
    homes = [
        [{**home[0], INPUT: 500 * (n % 4)}, *home[1:]] for n, home in enumerate(homes)
    ]
    trust = {
        **drawn_people(rng, YEAR, True, False)[0],
        INPUT: 800,
        "property_income": 3_000,
        "property_rental_income": 4_000,
        "savings_interest_income": 2_000,
        "part_2_capital_value": 12_000,
    }
    results = []
    for counted in (0, 5_000):
        beside = [*homes, [{**trust, "part_2_capital_income": counted}]]
        sim = drawn_simulation(beside, YEAR, lambda n: "LONDON")
        results.append(np.asarray(sim.calculate(HOUSING_BENEFIT, YEAR)))
    assert results[0][-1] != results[1][-1]
    np.testing.assert_array_equal(results[0][:-1], results[1][:-1])


@pytest.mark.parametrize("pension_age", [False, True], ids=["working", "pension"])
@pytest.mark.parametrize("year", [2016, 2021, 2024, 2027])
def test_limits_match_households_without_the_other_income(
    year, pension_age, monkeypatch
):
    highest, on_other = check_against_separate_runs(year, 48, pension_age, monkeypatch)
    # The draws reach both limits.
    assert (highest > on_other + 1).any() and (on_other > 0).any()
