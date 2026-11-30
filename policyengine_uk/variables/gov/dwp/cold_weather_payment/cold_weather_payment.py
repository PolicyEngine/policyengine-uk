from policyengine_uk.model_api import *


class cold_weather_payment(Variable):
    value_type = float
    entity = BenUnit
    definition_period = YEAR
    unit = GBP
    label = "Cold Weather Payment"
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/3",
        "https://www.legislation.gov.uk/nisr/2010/351/regulation/2/made",
    )

    def formula_2023(benunit, period, parameters):
        triggered = max_(
            0, benunit.household("cold_weather_payment_triggered_periods", period)
        )
        if not np.any(triggered):
            return benunit.empty_array()
        eligible = benunit("cold_weather_payment_eligible", period)
        amount = parameters(period).gov.dwp.cold_weather_payment.amount
        return triggered * eligible * amount
