from policyengine_uk.model_api import *


class would_receive_warm_home_discount(Variable):
    label = "Would receive the Warm Home Discount if eligible"
    documentation = (
        "Whether a household receiving a qualifying benefit would receive the "
        "Warm Home Discount rebate. The rebate is paid without a claim after "
        "DWP data is matched with supplier records, but not every recipient "
        "is matched. Households where the customer or their partner receives "
        "Pension Credit use the Pension Credit receipt rate. When account information "
        "is unavailable, the model uses that rate if any member receives Pension Credit."
    )
    entity = Household
    definition_period = YEAR
    value_type = bool

    def formula(household, period, parameters):
        p = parameters(period).gov.ofgem.warm_home_discount.receipt_rate
        person = household.members
        receives_pension_credit = household.any(
            person("warm_home_discount_customer_or_partner", period)
            & person("is_on_pension_credit", period)
        )
        rate = where(receives_pension_credit, p.pension_credit, p.other_benefits)
        draw = household("warm_home_discount_random_draw", period)
        return draw < rate
