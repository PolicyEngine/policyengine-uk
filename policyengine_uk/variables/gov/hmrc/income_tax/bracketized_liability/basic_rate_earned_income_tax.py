from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import (
    uses_welsh_income_tax,
    welsh_income_tax_scale,
)


class basic_rate_earned_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on earned income at the basic rate"
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007, s. 10",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )

    def formula(person, period, parameters):
        amount = person("basic_rate_earned_income", period)
        rates = parameters(period).gov.hmrc.income_tax.rates
        rate = where(
            uses_welsh_income_tax(person, period),
            welsh_income_tax_scale(rates).rates[0],
            rates.uk.rates[0],
        )
        return rate * amount
