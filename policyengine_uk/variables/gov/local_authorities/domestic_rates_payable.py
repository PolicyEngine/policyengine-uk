from policyengine_uk.model_api import *


class domestic_rates_payable(Variable):
    value_type = float
    entity = Household
    label = "Domestic rates charged after reliefs and reforms"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Abolition removes only Northern Ireland bills. An inconsistent "
        "domestic rates input elsewhere stays unchanged in both scenarios."
    )

    def formula(household, period, parameters):
        bill = household("domestic_rates_less_reliefs", period)
        if parameters(period).gov.contrib.abolish_domestic_rates:
            country = household("country", period)
            return where(country == country.possible_values.NORTHERN_IRELAND, 0, bill)
        return bill
