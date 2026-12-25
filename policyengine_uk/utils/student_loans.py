"""The income on which student loan repayments and interest are worked out."""

from policyengine_core.model_api import max_, min_, where

from policyengine_uk.utils.single_precision import whole_pence

# Reg. 29(5): income charged neither by ITEPA 2003 (pay, pensions and benefits)
# nor as trading profits (ITTOIA 2005 Part 2), and jobseeker's allowance. The
# model can't tell furnished holiday lets, which were earned until 2024-25, from
# other lets.
UNEARNED_INCOME = (
    "taxable_property_income",
    "taxable_savings_interest_income",
    "taxable_dividend_income",
    "taxable_miscellaneous_income",
    "jsa_contrib",
)
# Reg. 29(4)(d) and (g).
BENEFITS_NEVER_COUNTED = ("incapacity_benefit", "esa_contrib_reported")


def student_loan_income(person, period, parameters, pence=whole_pence):
    """Net income before Payroll Giving, less what the regulations leave out.

    Unearned income is left out unless it is over £2,000, when all of it counts
    (SI 2009/470 reg. 29(4)(c)). ``pence`` turns an amount that ``person`` gives
    into whole pence, to compare it with that limit. Incapacity benefit and
    employment and support allowance never count (reg. 29(4)(d) and (g)). None of
    these are Class 1 earnings either, so PAYE never deducts from them. The model
    does not know who files a tax return, so it counts unearned income over the
    limit for every borrower.

    Benefits in kind are not repayment income: Self Assessment leaves out
    the car benefits of ITEPA 2003 Part 3 Chapter 6 (SI 2009/470 reg.
    29(4)(e)), and PAYE deducts repayments from Class 1 earnings only
    (reg. 41). Plan 2 interest income is the same income (reg. 21A(11)).

    Allowable deductions come off pay and benefits together (ITEPA 2003
    s. 11), so where they exceed pay, taxable employment income holds only
    part of the benefits. Taxable employment income is the pay and benefits
    less deductions, floored at zero, so it holds the smaller of itself and
    the benefits: only that much comes off.

    Payroll Giving donations go back on first. They reduce taxable pay (ITEPA
    2003 s. 713) but not Class 1 earnings, so PAYE deducts repayments from pay
    before the donation (regs. 41 and 44). Self Assessment starts from total
    income, which is after the donation (reg. 29(4)). The model does not know
    who repays through Self Assessment, so it treats every borrower's donation
    as PAYE does.
    """
    donation = person("payroll_giving", period)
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
