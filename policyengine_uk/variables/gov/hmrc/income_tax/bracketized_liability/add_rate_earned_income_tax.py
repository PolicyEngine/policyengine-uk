from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import earned_income_band_rate


class add_rate_earned_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Income tax on earned income at the additional or Scottish top rate"
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2007/3/section/10",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/11A",
    ]

    def formula(person, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        amount = person("add_rate_earned_income", period)
        return amount * earned_income_band_rate(person, period, rates, 2)
