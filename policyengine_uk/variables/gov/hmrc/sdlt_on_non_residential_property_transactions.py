from policyengine_uk.model_api import *
from policyengine_uk.utils.land_transaction_tax import purchase_tax


class sdlt_on_non_residential_property_transactions(Variable):
    label = "Stamp Duty on non-residential property"
    documentation = (
        "Tax charge from purchase of non-residential property. When "
        "gov.hmrc.stamp_duty.non_residential.purchase_charged_on_whole_price "
        "holds true, HMRC charges the whole price at the rate for the band "
        "the price falls in: the highest band whose threshold the price "
        "exceeds, or no band, and so no tax, when the price exceeds no "
        "threshold. When it holds false, HMRC charges each band's rate on the "
        "slice of the price in that band."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/section/55"

    def formula(household, period, parameters):
        non_residential = parameters(period).gov.hmrc.stamp_duty.non_residential
        price = household("non_residential_property_purchased", period)
        return purchase_tax(
            non_residential.purchase,
            price,
            non_residential.purchase_charged_on_whole_price,
        )
