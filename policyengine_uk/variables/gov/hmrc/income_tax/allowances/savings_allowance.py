from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    exact_total,
    income_tax_base,
    income_tax_base_name,
)
from policyengine_uk.utils.single_precision import exact_difference


class savings_allowance(Variable):
    value_type = float
    entity = Person
    label = "Savings Allowance for the year"
    documentation = (
        "The Personal Savings Allowance (ITA 2007 s. 12B): the basic amount "
        "with no higher-rate income, the higher amount with higher-rate but "
        "no additional-rate income, and the additional amount (nil) with any "
        "additional-rate income. For a Scottish or Welsh taxpayer, s. "
        "12B(8)(a)(iv) and (b)(iv) count as higher- or additional-rate income "
        "what would be charged at those rates if they were not a Scottish or "
        "Welsh taxpayer, so the bands are the rest-of-UK ones for everyone. "
        "For Scottish taxpayers, tax_band also uses Scottish limits for "
        "non-savings income. This calculation uses the rest-of-UK limits "
        "directly. Like tax_band's rest-of-UK band, it takes taxable income "
        "as net income less allowances, and Parliament raises the basic and "
        "higher rate limits by the grossed-up gift (ITA 2007 s. 414(2)(b))."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2007/3/section/12B"
    unit = GBP

    def formula(person, period, parameters):
        income_tax = parameters(period).gov.hmrc.income_tax
        amounts = income_tax.allowances.personal_savings_allowance
        thresholds = income_tax.rates.uk.thresholds
        # Net income, not adjusted net income: adjusted net income deducts
        # the grossed-up Gift Aid gift (s. 58), which instead raises the rate
        # limits (s. 414(2)(b)) that decide the band.
        # Take the gift off the income, which comes to the same, and work to the
        # penny: a 32-bit sum can put income exactly at a limit above it.
        income_above_gift = exact_difference(
            income_tax_base(person, "net_income", period),
            exact_total(person, period, income_tax_base_name(person, "allowances")),
            person("gift_aid_grossed_up", period),
        ).astype(np.float32)
        basic_rate_limit = np.float32(thresholds[1])
        higher_rate_limit = np.float32(thresholds[2])
        # Income up to a limit is charged at the lower rate and only income
        # above it at the higher one (ITA 2007 s. 10(2)-(3)), so taxable
        # income exactly at a limit has none in the band above.
        return select(
            [
                income_above_gift > higher_rate_limit,
                income_above_gift > basic_rate_limit,
            ],
            [amounts.additional, amounts.higher],
            default=amounts.basic,
        )
