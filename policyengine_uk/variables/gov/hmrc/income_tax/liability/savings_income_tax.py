from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import savings_income_rates


class savings_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on savings income"
    documentation = (
        "If you override this amount for anyone, enter it for everyone for that year. "
        "Omitted entries count as zero."
    )
    definition_period = YEAR
    reference = dict(
        title="Income Tax Act 2007, s. 11D",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/11D",
    )
    unit = GBP

    def formula(person, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        savings_rates = savings_income_rates(rates, period.start.year)
        basic_rate_amount = person("basic_rate_savings_income", period)
        higher_rate_amount = person("higher_rate_savings_income", period)
        add_rate_amount = person("add_rate_savings_income", period)
        return (
            savings_rates.basic * basic_rate_amount
            + savings_rates.higher * higher_rate_amount
            + savings_rates.additional * add_rate_amount
        )
