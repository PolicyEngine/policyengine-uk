from policyengine_uk.model_api import *


class annualised_main_residence_sdlt(Variable):
    label = "Annualised SDLT on the main residence"
    documentation = (
        "Stamp Duty Land Tax on the main residence weighted by the annual "
        "purchase probability and the first-time buyer share. This estimate "
        "is independent of the purchase flags used by expected_sdlt for "
        "this year's transactions. No tax total includes this charge."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "sdlt_liable"
    reference = "https://www.gov.uk/stamp-duty-land-tax/residential-property-rates"

    def formula(household, period):
        probability = household("main_residence_purchase_probability", period)
        share = household("main_residence_first_purchase_share", period)
        first = household("main_residence_sdlt_if_first_purchase", period)
        other = household("main_residence_sdlt_if_other_purchase", period)
        return probability * (share * first + (1 - share) * other)
