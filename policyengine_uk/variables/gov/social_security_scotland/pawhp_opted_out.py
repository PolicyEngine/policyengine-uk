from policyengine_uk.model_api import *


class pawhp_opted_out(Variable):
    value_type = bool
    entity = Person
    label = "Opted out of Pension Age Winter Heating Payment"
    documentation = (
        "Whether an opt-out request is in effect for this payment. "
        "From winter 2025–26 the request sets payment to zero and the "
        "person retains their entitlement."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ssi/2025/282/regulation/8/made"
