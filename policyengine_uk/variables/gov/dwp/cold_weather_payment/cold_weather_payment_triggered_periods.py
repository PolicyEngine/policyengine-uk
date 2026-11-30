from policyengine_uk.model_api import *


class cold_weather_payment_triggered_periods(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    unit = "period"
    label = "Cold Weather Payment periods triggered"
    default_value = 0
    documentation = (
        "Number of distinct seven-day Cold Weather Payment periods triggered "
        "at the household's designated weather station in the model year. "
        "Enter the official count after applying the rules for overlapping "
        "forecasts and recordings. With no input the model uses zero."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/2",
        "https://www.legislation.gov.uk/nisr/2017/55/regulation/2/made",
    )
