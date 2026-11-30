from policyengine_uk.model_api import *


class carer_support_payment_overlapping_benefits(Variable):
    value_type = float
    entity = Person
    label = "Total benefits that overlap with Carer Support Payment"
    documentation = (
        "The annual sum of the modelled benefits listed in regulation 16(3) "
        "that reduce Carer Support Payment under regulation 16(2). The "
        "model counts the whole Widowed Parent's Allowance input because "
        "it does not identify the additional pension that regulation "
        "16(3)(e) excludes."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2023/302/regulation/16"
    adds = "gov.social_security_scotland.carer_support_payment.overlapping_benefits"
