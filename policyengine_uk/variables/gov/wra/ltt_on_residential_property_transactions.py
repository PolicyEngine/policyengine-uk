from policyengine_uk.model_api import *


class ltt_on_residential_property_transactions(Variable):
    label = "LTT on residential property"
    documentation = "Land Transaction Tax charge on residential purchases. An additional dwelling below the higher-rates minimum is charged at the main rates."
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/anaw/2017/1/schedule/5/paragraph/3"

    def formula(household, period, parameters):
        if period.start.year < 2018:
            return household.filled_array(0)

        ltt = parameters(period).gov.wra.land_transaction_tax
        main_home_price = household("main_residential_property_purchased", period)
        primary_residential_purchase_tax = ltt.residential.primary.calc(main_home_price)
        second_home_price = household(
            "additional_residential_property_purchased", period
        )
        additional_residential_purchase_tax = where(
            second_home_price >= ltt.residential.higher_rate_minimum,
            ltt.residential.higher_rate.calc(second_home_price),
            ltt.residential.primary.calc(second_home_price),
        )
        return primary_residential_purchase_tax + additional_residential_purchase_tax
