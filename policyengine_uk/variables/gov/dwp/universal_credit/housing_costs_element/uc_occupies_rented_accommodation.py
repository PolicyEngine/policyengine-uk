from policyengine_uk.model_api import *


class uc_occupies_rented_accommodation(Variable):
    value_type = bool
    default_value = True
    entity = BenUnit
    definition_period = YEAR
    label = (
        "Ordinary rented accommodation meets the Universal Credit occupation condition"
    )
    documentation = (
        "Whether the accommodation for the benefit unit’s ordinary rent meets "
        "the Universal Credit occupation condition, including treated occupation. "
        "The model assumes that a benefit unit with ordinary rent occupies the "
        "accommodation as its home unless the caller supplies false."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/25",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/3",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/26",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/3",
    )
