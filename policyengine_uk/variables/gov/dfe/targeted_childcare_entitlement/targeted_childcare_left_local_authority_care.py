from policyengine_uk.model_api import *


class targeted_childcare_left_local_authority_care(Variable):
    value_type = bool
    entity = Person
    label = "Left local authority care under a qualifying order for targeted childcare"
    documentation = (
        "Whether the child left English or Welsh local authority care as "
        "a result of an adoption order, special guardianship order or "
        "child arrangements order specifying with whom or when they live."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"
