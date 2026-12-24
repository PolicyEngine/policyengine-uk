from policyengine_uk.model_api import *


class cold_weather_payment_periods(Variable):
    label = "Cold Weather Payment periods over the winter"
    documentation = (
        "Seven-day cold periods that trigger a Cold Weather Payment where "
        "this household lives, over the winter of 1 November to 31 March. "
        "That winter falls within the model's year of April to March. The "
        "law counts the periods at the weather station for the claimant's "
        "postcode. The model has the region only, so it takes the region's "
        "average (gov.dwp.cold_weather_payment.periods), which need not be a "
        "whole number. Enter a number here to give a household its own winter. "
        "A negative number counts as none, and a home in Scotland gets no "
        "payment from winter 2022-23, whatever the number."
    )
    value_type = float
    entity = Household
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/1988/1724/regulation/2",
        "https://www.gov.uk/government/collections/social-fund-cold-weather-payments",
    )

    def formula(household, period, parameters):
        periods = parameters(period).gov.dwp.cold_weather_payment.periods
        country = household("country", period)
        countries = country.possible_values
        # A situation can give the country without the region, so the region
        # decides only within England.
        return select(
            [
                country == countries.WALES,
                country == countries.SCOTLAND,
                country == countries.NORTHERN_IRELAND,
                country == countries.UNKNOWN,
            ],
            [
                periods.WALES,
                periods.SCOTLAND,
                periods.NORTHERN_IRELAND,
                periods.UNKNOWN,
            ],
            default=periods[household("region", period)],
        )
