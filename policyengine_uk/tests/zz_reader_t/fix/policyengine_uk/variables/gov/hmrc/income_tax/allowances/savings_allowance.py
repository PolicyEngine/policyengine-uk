from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import income_tax_base, investment_gift_relief
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import supplied_input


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
        taxable_income = income_tax_base(
            person, "net_income", period
        ) - income_tax_base(person, "allowances", period)
        ani = supplied_input(person, "adjusted_net_income", period)
        if ani is not None:
            # Restoring a gift to supplied income and deducting it again can
            # leave a 32-bit step over a limit. Work it out in whole pence,
            # where a gift relieved in full cancels.
            relief = investment_gift_relief(person, period, parameters)
            pence = whole_pence(ani) + whole_pence(person("gift_aid_grossed_up", period))
            pence += whole_pence(person("pension_contributions_relief", period))
            pence += whole_pence(relief)
            for name in person.simulation.tax_benefit_system.variables["allowances"].adds:
                pence -= whole_pence(person(name, period))
            same = np.abs(pence / 100 - taxable_income) < 0.1
            taxable_income = where((relief > 0) & same, pence / 100, taxable_income)
        gross_gift = person("gift_aid_grossed_up", period)
        basic_rate_limit = thresholds[1] + gross_gift
        higher_rate_limit = thresholds[2] + gross_gift
        # Income up to a limit is charged at the lower rate and only income
        # above it at the higher one (ITA 2007 s. 10(2)-(3)), so taxable
        # income exactly at a limit has none in the band above.
        return select(
            [taxable_income > higher_rate_limit, taxable_income > basic_rate_limit],
            [amounts.additional, amounts.higher],
            default=amounts.basic,
        )
