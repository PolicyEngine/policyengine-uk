from policyengine_uk.model_api import *


class lbtt_on_residential_property_transactions(Variable):
    label = "LBTT on residential property"
    documentation = "LBTT charge on residential purchases, including the Additional Dwelling Supplement when the additional purchase meets the minimum consideration."
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/asp/2013/11/schedule/2A/paragraph/2"
    defined_for = "lbtt_liable"

    def formula(household, period, parameters):
        lbtt = parameters(period).gov.revenue_scotland.lbtt
        # Tax on main-home purchases
        price = household("main_residential_property_purchased", period)
        residential_purchase_qualifies_as_first_buy = household(
            "main_residential_property_purchased_is_first_home", period
        )
        ordinary_tax = lbtt.residential.rate.calc(price)
        # "Relief may be claimed" (Sch. 4A para. 1), so nobody pays more for it.
        main_residential_purchase_tax = where(
            residential_purchase_qualifies_as_first_buy,
            min_(lbtt.residential.first_time_buyer_rate.calc(price), ordinary_tax),
            ordinary_tax,
        )
        # Tax on second-home purchases
        second_home_price = household(
            "additional_residential_property_purchased", period
        )
        lbtt2 = lbtt.residential.rate.calc(second_home_price)
        surcharge = where(
            second_home_price >= lbtt.residential.additional_residence_minimum,
            lbtt.residential.additional_residence_surcharge * second_home_price,
            0,
        )
        additional_residential_purchase_tax = lbtt2 + surcharge
        return main_residential_purchase_tax + additional_residential_purchase_tax
