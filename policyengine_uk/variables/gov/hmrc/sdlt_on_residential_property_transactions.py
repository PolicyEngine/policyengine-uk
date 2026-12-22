from policyengine_uk.model_api import *


def main_residence_sdlt(price, first_home, main):
    """Apply the main-home schedule, retaining pence at the relief limit."""
    return where(
        first_home & (price <= main.first.max),
        main.first.rate.calc(price),
        main.subsequent.calc(price),
    )


class sdlt_on_residential_property_transactions(Variable):
    label = "Stamp Duty on residential property"
    documentation = (
        "Tax charge from purchase of residential property. HMRC charges a "
        "purchase of an additional dwelling at the higher rates when "
        "gov.hmrc.stamp_duty.residential.purchase.additional.higher_rates_apply "
        "holds true, and at the main rates when it holds false."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/section/55"

    def formula(household, period, parameters):
        stamp_duty = parameters(period).gov.hmrc.stamp_duty
        main_residential_purchase_tax = main_residence_sdlt(
            household("main_residential_property_purchased", period),
            household("main_residential_property_purchased_is_first_home", period),
            stamp_duty.residential.purchase.main,
        )
        # Tax on second-home purchases: the higher rates for additional
        # dwellings once they apply, and the main rates before then.
        additional = stamp_duty.residential.purchase.additional
        second_home_price = household(
            "additional_residential_property_purchased", period
        )
        chargeable = where(second_home_price < additional.min, 0, second_home_price)
        additional_residential_purchase_tax = where(
            additional.higher_rates_apply,
            additional.rate.calc(chargeable),
            stamp_duty.residential.purchase.main.subsequent.calc(second_home_price),
        )
        return main_residential_purchase_tax + additional_residential_purchase_tax
