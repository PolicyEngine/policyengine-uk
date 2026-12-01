from policyengine_uk.model_api import *


class carer_support_payment_overlapping_benefits_weekly(Variable):
    value_type = float
    entity = Person
    label = "Benefits overlapping with Carer Support Payment for the award week"
    documentation = (
        "The total of the overlapping benefits in regulation 16(3) for "
        "the award week beginning on the input's Sunday. Supply the "
        "underlying award for the same Sunday, using £0 for a week with "
        "no underlying award."
    )
    definition_period = DAY
    default_value = -1
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"
