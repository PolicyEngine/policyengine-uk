from policyengine_uk.model_api import *


class cannot_reasonably_share_bedroom_due_to_disability(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Cannot reasonably share a bedroom because of disability"
    documentation = (
        "Set this for a child who cannot reasonably share a bedroom with "
        "another child or a joint renter who cannot reasonably share with "
        "the other joint renter. The Universal Credit size criteria check "
        "qualifying disability payments and whether the arrangement needs "
        "more bedrooms."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )
