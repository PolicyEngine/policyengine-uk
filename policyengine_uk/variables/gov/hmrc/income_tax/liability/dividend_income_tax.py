from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    calc_income_tax_with_gift_aid,
    dividend_scale_after_tax_credit,
    income_tax_base,
)


class dividend_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on dividend income"
    documentation = (
        "Income tax at the dividend rates. Before 2016-17 this is after the "
        "dividend tax credit, which cannot make it negative."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Income Tax Act 2007, s. 13",
            href="https://www.legislation.gov.uk/ukpga/2007/3/section/13",
        ),
        dict(
            title="Income Tax (Trading and Other Income) Act 2005, s. 397, as at 6 April 2015",
            href="https://www.legislation.gov.uk/ukpga/2005/5/section/397/2015-04-06",
        ),
    ]
    unit = GBP

    def formula(person, period, parameters):
        dividend_scale = dividend_scale_after_tax_credit(
            parameters(period).gov.hmrc.income_tax.rates
        )
        # Dividends are the highest part of income, above savings and all
        # non-savings income, property income included (ITA 2007 s. 16).
        other_income = person("non_savings_taxable_income", period) + max_(
            0,
            income_tax_base(person, "taxable_savings_interest_income", period)
            - person("received_allowances_savings_income", period),
        )
        dividends_after_allowances = max_(
            0,
            income_tax_base(person, "taxable_dividend_income", period)
            - person("received_allowances_dividend_income", period),
        )
        dividend_allowance = min_(
            parameters(period).gov.hmrc.income_tax.allowances.dividend_allowance,
            dividends_after_allowances,
        )
        gross_gift = person("gift_aid_grossed_up", period)
        tax_with_dividends = calc_income_tax_with_gift_aid(
            dividend_scale, other_income + dividends_after_allowances, gross_gift
        )
        tax_with_dividend_allowance = calc_income_tax_with_gift_aid(
            dividend_scale, other_income + dividend_allowance, gross_gift
        )
        return max_(0, tax_with_dividends - tax_with_dividend_allowance)
