"""Income tax on a person's earnings, as Universal Credit deducts it.

Shared by uc_income_tax_on_earnings and uc_income_tax_on_trade, so both
take the same slice of the same tax computation.
"""

import numpy as np
from policyengine_core.model_api import add, max_, min_

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.income_tax import (
    add_with_statutory_marriage_allowance,
    calc_main_income_tax,
    income_tax_base,
    income_tax_base_name,
)
from policyengine_uk.utils.income_tax_allocation import default_order_deductions
from policyengine_uk.utils.income_tax_reductions import add_step_6_reductions


def earnings_tax_reductions(person, period, parameters):
    """The Step 6 tax reductions that come off the tax on earnings first.

    All of them except the finance-cost reduction, which comes off the tax on
    property income first, so only the part larger than that tax counts here.
    """
    income_tax = parameters(period).gov.hmrc.income_tax
    step_6 = income_tax.step_6_tax_reductions
    property_relief = "property_finance_cost_relief"
    earnings_reductions = [name for name in step_6 if name != property_relief]
    reductions = add_step_6_reductions(person, period, earnings_reductions)
    if property_relief in step_6:
        return reductions + max_(
            0, person(property_relief, period) - person("property_income_tax", period)
        )
    return reductions


def _taxable_earnings_components(p, include_trade):
    """Earnings included in the UC tax estimate under the current rules."""
    components = ["taxable_employment_income", "taxable_miscellaneous_income"]
    if include_trade:
        components.append("taxable_self_employment_income")
    bi = p.gov.contrib.ubi_center.basic_income.interactions
    if bi.include_in_means_tests and bi.include_in_taxable_income:
        components.append("basic_income")
    exclusions = p.gov.hmrc.income_tax.earned_taxable_income_exclusions
    return [name for name in components if name not in exclusions]


def uc_taxable_unearned_miscellaneous_income(person, period):
    """The part of taxable_miscellaneous_income that is UC unearned income.

    The trading allowance relieves only income charged under ITTOIA 2005 Part
    5 Chapter 8, which the unearned part leaves out, so all of the relief
    comes off the rest.
    """
    return min_(
        person("uc_unearned_miscellaneous_income", period),
        max_(0, person("taxable_miscellaneous_income", period)),
    )


def _without_unearned_part(whole, unearned):
    """What is left of miscellaneous income in earnings, worked out in pence.

    Every amount is stored to about seven figures. Adding the whole to pay and
    then taking the unearned part off again can move the pay by a fraction of
    a penny, enough to cross an exact limit such as the benefit cap's earnings
    exception. So work this out first, and add only the result to pay. With no
    unearned part the whole stays as it is stored.
    """
    rest_in_pence = np.round((exact_amount(whole) - exact_amount(unearned)) * 100)
    rest = (max_(0, rest_in_pence) / 100).astype(whole.dtype)
    return np.where(unearned > 0, rest, whole)


def uc_earned_miscellaneous_income(person, period):
    """Miscellaneous income in UC earnings, before the trading allowance."""
    return _without_unearned_part(
        person("miscellaneous_income_before_trading_allowance", period),
        person("uc_unearned_miscellaneous_income", period),
    )


def uc_taxable_earned_miscellaneous_income(person, period):
    """The part of taxable_miscellaneous_income in UC earnings."""
    return _without_unearned_part(
        person("taxable_miscellaneous_income", period),
        uc_taxable_unearned_miscellaneous_income(person, period),
    )


def add_uc_earnings(person, period, components):
    """Add the components of earnings, without unearned miscellaneous income."""
    earned_parts = {
        "miscellaneous_income_before_trading_allowance": uc_earned_miscellaneous_income,
        "taxable_miscellaneous_income": uc_taxable_earned_miscellaneous_income,
    }
    return sum(
        earned_parts[name](person, period)
        if name in earned_parts
        else add(person, period, [name])
        for name in components
    )


def _taxable_earnings(person, period, p, include_trade, *, pay_only=False):
    """Taxable earnings for UC, without unearned miscellaneous income."""
    components = _taxable_earnings_components(p, include_trade)
    if pay_only:
        components = [
            name for name in components if name == "taxable_employment_income"
        ]
    return add_uc_earnings(person, period, components)


def uc_payroll_report(person, period, parameters, *, non_trade_tax=None):
    """Return the deduction and who can use it in place of the estimate.

    UC supplies the estimate excluding trade tax. Other schemes requesting
    payroll alone still require the report to cover their entire slice.
    """
    reported = person("employment_income_tax_paid", period)
    eligible = np.isfinite(reported) & (reported >= 0)
    if not eligible.any():
        return reported, eligible

    eligible &= (
        (person("employment_income", period) > 0)
        | (person("statutory_sick_pay", period) > 0)
        | (person("statutory_maternity_pay_received", period) > 0)
        | (person("statutory_paternity_pay_received", period) > 0)
    )
    # Trade tax is deducted separately. Only UC supplies the estimate
    # needed to separate the tax on other work from the tax on pay.
    for component in _taxable_earnings_components(
        parameters(period), include_trade=False
    ):
        if component == "taxable_employment_income":
            continue
        if component != "taxable_miscellaneous_income":
            eligible &= person(component, period) == 0
            continue
        other = uc_taxable_earned_miscellaneous_income(person, period) != 0
        if non_trade_tax is None or not (eligible & other).any():
            eligible &= ~other
            continue
        country = person.household("country", period)
        eligible &= ~(other & (country == country.possible_values.NORTHERN_IRELAND))
        if (eligible & other).any():
            # Reg 55(5)(b): replace only the tax on the job, giving
            # it first use of allowances as in the trade split.
            pay_tax = uc_income_tax_on_earnings_slice(
                person, period, parameters, include_trade=False, pay_only=True
            )
            reported = reported + np.where(other, max_(0, non_trade_tax - pay_tax), 0)
    return reported, eligible


def uc_income_tax_on_earnings_slice(
    person, period, parameters, include_trade=True, *, pay_only=False
):
    """Income tax on the person's earnings taken as the lowest slice of income.

    With ``include_trade`` false, the slice is the person's employment and
    miscellaneous earnings alone, below their trading profits: the tax they
    would pay on those earnings if they had no trade, as PAYE codes give the
    personal allowance to the employment first.
    """
    # Reg. 55(5)(b) deducts income tax paid by the person "in respect of
    # the employment" and reg. 57(2) step 3 income tax paid "in respect
    # of any trade". Neither says how to split a person's tax when they
    # also have other income. The helper takes earnings as the lowest
    # slice of their non-savings income, after the allowances set against
    # non-savings income first: savings and dividends sit above earnings
    # and other non-savings income (as in ITA 2007 s. 16), property
    # income above the rest of it (as in s. 16A from 2027-28), and other
    # non-savings income (private pensions, State Pension, taxable
    # benefits, unearned miscellaneous income) above earnings. So tax on
    # other income never comes off earnings. Under RTI, DWP deducts the PAYE actually taken on the job,
    # which can include tax on a State Pension coded against it; the
    # model leaves that out.
    p = parameters(period)
    income_tax = p.gov.hmrc.income_tax
    # earned_taxable_income is net income less the incomes and
    # allowances on the exclusions list. Read that list, so a reform
    # that changes it (for example one that exempts pensions) is
    # followed here.
    exclusions = list(income_tax.earned_taxable_income_exclusions)
    excluded_incomes = [
        variable
        for variable in exclusions
        if variable in income_tax.adjusted_net_income_components
    ]
    earnings = _taxable_earnings(person, period, p, include_trade, pay_only=pay_only)
    # The slice follows the order non-savings, savings, dividends, not the
    # least-tax share of the reliefs and allowances (ITA 2007 s. 25(2)):
    # the model follows PAYE coding, which sets the allowances against the
    # job; moving them onto savings or dividends to lower the year's tax
    # would otherwise raise the tax on earnings. So the earnings slice reads
    # the old order's deductions, and more savings or dividends raise it
    # only by taking away a Step 6 tax reduction, as when they fail a
    # Marriage Allowance recipient on the rate test.
    default = default_order_deductions(person, period)
    # The income left in earned taxable income before allowances, under
    # that order. The part of it above earnings is the person's other
    # non-savings income. Trade loss relief comes off that other income
    # first; net_income deducts all of it, so add back the part the order
    # sets against savings and dividends.
    income_in_base = (
        income_tax_base(person, "net_income", period)
        + default.relief_against_savings_and_dividends
        - add_with_statutory_marriage_allowance(
            person,
            period,
            [income_tax_base_name(person, name) for name in excluded_incomes],
            "earned_taxable_income_exclusions",
        )
    )
    other_income = max_(0, income_in_base - earnings)
    # Earned taxable income under that order: the exclusions with the old
    # order's allowances against non-savings income in place of the share's.
    excluded = add_with_statutory_marriage_allowance(
        person,
        period,
        [
            income_tax_base_name(person, variable)
            for variable in exclusions
            if variable != "received_allowances_earned_income"
        ],
        "earned_taxable_income_exclusions",
    )
    if "received_allowances_earned_income" in exclusions:
        excluded = excluded + default.earned
    earned_taxable = max_(
        0,
        income_tax_base(person, "net_income", period)
        + default.relief_against_savings_and_dividends
        - excluded,
    )
    taxable_earnings = max_(0, earned_taxable - other_income)
    rates = income_tax.rates
    gross_gift = person("gift_aid_grossed_up", period)
    tax = calc_main_income_tax(person, period, rates, taxable_earnings, gross_gift)
    # Tax reductions (for example the married couple's allowance) come
    # off the tax on earnings first, as allowances do. So the deduction
    # never exceeds the income tax the person pays, never includes a
    # charge such as the High Income Child Benefit Charge, and does not
    # move when other income absorbs more or less of a reduction. The
    # exception is the finance-cost reduction, which is given on property
    # profits and limited by them (ITTOIA 2005 s. 274AA), so it comes off
    # the tax on property income first. Only a part larger than that tax
    # (possible where Scottish rates on property income are below the
    # reduction's rate) comes off the tax on earnings.
    return max_(0, tax - earnings_tax_reductions(person, period, parameters))


def tax_from_withdrawn_allowance(person, period, parameters, income, first):
    """Tax that ITA 2007 s. 423 brings back on ``income``.

    A donor whose tax doesn't cover their gifts loses allowances until it does.
    The income ``first`` uses the Personal Allowance first, and the rest covers
    ``income``. Without it the top of ``income`` is taxed at the rates of the
    donor's nation. What s. 424 adds falls on no income, so it isn't counted.
    """
    rates = parameters(period).gov.hmrc.income_tax.rates
    gross_gift = person("gift_aid_grossed_up", period)
    income = max_(0, income)
    allowance = max_(0, person("personal_allowance", period) - max_(0, first))
    covered, uncovered = (
        calc_main_income_tax(person, period, rates, taxed, gross_gift)
        for taxed in (income - min_(allowance, income), income)
    )
    return min_(person("gift_aid_charge", period), max_(0, uncovered - covered))


def tax_on_trade_from_withdrawn_allowance(person, period, parameters):
    """UC reg. 57(2) step 3 includes s. 423 tax on profits only."""
    if not (person("gift_aid_charge", period) > 0).any():
        return person.empty_array()
    profit = person("taxable_self_employment_income", period)
    wages = person("taxable_employment_income", period)
    return tax_from_withdrawn_allowance(person, period, parameters, profit, wages)
