from policyengine_uk.model_api import *


class add_rate_earned_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Tax on earned income in the UK additional-rate band"
    documentation = (
        "Multiplies the intermediate band amount by the main UK additional rate. The "
        "earned_income_tax formula calculates the modelled liability."
    )
    definition_period = YEAR
    unit = GBP
    reference = dict(
        title="Income Tax Act 2007, s. 10",
        href="https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )

    def formula(person, period, parameters):
        amount = person("add_rate_earned_income", period)
        return parameters(period).gov.hmrc.income_tax.rates.uk.rates[2] * amount
