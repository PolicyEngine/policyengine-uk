"""The income on which student loan repayments and interest are worked out."""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, max_, min_, where

from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import replaces_definition
from policyengine_uk.variables.gov.hmrc.national_insurance.class_1.ni_class_1_income import (
    ni_class_1_income,
)

# Reg. 29(5): income charged neither by ITEPA 2003 (pay, pensions and benefits)
# nor as trading profits (ITTOIA 2005 Part 2), and jobseeker's allowance.
# The unanswered Plan 2 estimate keeps the original list, including all rent.
UNEARNED_INCOME = (
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "jsa_contrib",
)
# Reg. 29(4)(d) and (g).
BENEFITS_NEVER_COUNTED = (
    "incapacity_benefit",
    "esa_contrib_reported_or_calculated",
)


def student_loan_income(person, period, parameters, pence=whole_pence):
    """The income a borrower's repayments are worked out on.

    For a borrower who files a tax return
    (``student_loan_repaid_through_tax_return``) it is total income (SI 2009/470
    reg. 29(4)), and that covers their pay too. What payroll took from that pay
    still stands where it is more (``student_loan_repayment``). Any other borrower
    repays through payroll, on Class 1 earnings alone (regs. 41 and 44), so
    pensions, savings, dividends and rent never count for them. Plan 2 interest
    income is the same income, on the same split (reg. 21A(11)), once the borrower
    has answered ``in_plan_2_course_period``.

    ``pence`` turns an amount that ``person`` gives into whole pence, to compare
    unearned income with its limit.
    """
    return where(
        person("student_loan_repaid_through_tax_return", period) > 0,
        tax_return_income(person, period, parameters, pence),
        max_(person("ni_class_1_income", period), 0),
    )


def tax_return_income(person, period, parameters, pence):
    """Total income under SI 2009/470 reg. 29(4), before the threshold.

    Unearned income is left out unless it is over £2,000, when all of it counts
    (reg. 29(4)(c)). Incapacity benefit and employment and support allowance
    never count (reg. 29(4)(d) and (g)), nor do benefits in kind (reg.
    29(4)(e)).

    Allowable deductions come off pay and benefits together (ITEPA 2003
    s. 11), so where they exceed pay, taxable employment income holds only
    part of the benefits. Taxable employment income is the pay and benefits
    less deductions, floored at zero, so it holds the smaller of itself and
    the benefits: only that much comes off.

    Pension contributions that get tax relief come off once (reg. 29(4)(j)).
    ``net_income`` is before all of that relief, so the relief under a net pay
    arrangement and the relief at source both come off here. Pay is after any
    salary sacrifice already.

    ``net_income`` is after trade losses (reg. 29(4)(h)) and Payroll Giving
    donations, which come off pay before total income (ITEPA 2003 s. 713).
    """
    benefits_in_income = min_(
        person("taxable_employment_income", period),
        person("benefits_in_kind", period),
    )
    unearned = [person(name, period) for name in UNEARNED_INCOME]
    unearned_pence = sum(pence(amount) for amount in unearned)
    if period.start.year < 2025:
        # Reg. 29(5)(b): the UK profit is already in net income. ITA 2007
        # s. 127(2) ceased to apply in 2025-26 (FA 2025 Sch. 5 paras 3, 12).
        # Convert each amount before subtraction to preserve penny boundaries.
        index = UNEARNED_INCOME.index("taxable_property_income")
        qualifying = min_(
            max_(0, unearned[index]),
            max_(0, person("uk_furnished_holiday_let_profit", period)),
        )
        unearned_pence = unearned_pence - pence(qualifying)
        unearned[index] = unearned[index] - qualifying
    limit = parameters(period).gov.hmrc.student_loans.unearned_income_limit
    over_limit = unearned_pence > whole_pence(limit)
    left_out = where(over_limit, 0, sum(unearned))
    left_out += sum(person(name, period) for name in BENEFITS_NEVER_COUNTED)
    left_out += person("pension_contributions_relief", period)
    return max_(person("net_income", period) - benefits_in_income - left_out, 0)


def interest_income_without_an_answer(person, period, parameters, pence):
    """Income for the estimate of Plan 2 interest where nobody has said whether
    the borrower is in the course period (``in_plan_2_course_period``).

    It takes total income for everybody and puts Payroll Giving donations back,
    as the model did for repayments too until it told payroll from tax returns.
    """
    donation = person("payroll_giving_deduction", period)
    benefits_in_income = min_(
        person("taxable_employment_income", period) + donation,
        person("benefits_in_kind", period),
    )
    unearned = sum(person(name, period) for name in UNEARNED_INCOME)
    unearned_pence = sum(pence(person(name, period)) for name in UNEARNED_INCOME)
    limit = parameters(period).gov.hmrc.student_loans.unearned_income_limit
    left_out = where(unearned_pence > whole_pence(limit), 0, unearned)
    left_out += sum(person(name, period) for name in BENEFITS_NEVER_COUNTED)
    return max_(
        person("net_income", period) + donation - benefits_in_income - left_out, 0
    )


def payroll_repayment(rate, person, period, threshold):
    """A year of monthly deductions from equal pay, each cut to a whole pound.

    SI 2009/470 reg. 44: the rate applies to the month's earnings over a
    twelfth of the threshold, and "the pence are to be ignored".
    """
    # The stored Class 1 sum can lose a penny at a whole-pound deduction.
    # Keep a supplied or reformed total in place of the usual components.
    if replaces_definition(person, ni_class_1_income, period):
        earnings = whole_pence(person("ni_class_1_income", period))
    else:
        earnings = sum(
            whole_pence(person(name, period)) for name in ni_class_1_income.adds
        )
    excess = max_(0, earnings - whole_pence(threshold)) / 100
    # The rate is stored in 32 bits, and a deduction of exactly £30 must not come
    # out a hair under it. A penny more pay a year moves a month's deduction by at
    # least 50 times the tolerance.
    rate = np.round(np.asarray(rate, dtype=np.float64), 6)
    return MONTHS_IN_YEAR * np.floor(rate * excess / MONTHS_IN_YEAR + 1e-6)
