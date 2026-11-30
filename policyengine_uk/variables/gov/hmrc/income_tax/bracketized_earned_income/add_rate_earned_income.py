from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import earned_income_band_amount


class add_rate_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Earned income (non-savings, non-dividend) at the additional or Scottish top rate"
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/ukpga/2007/3/section/10",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/11A",
    ]

    def formula(person, period, parameters):
        rates = parameters(period).gov.hmrc.income_tax.rates
        return earned_income_band_amount(person, period, rates, 2)
