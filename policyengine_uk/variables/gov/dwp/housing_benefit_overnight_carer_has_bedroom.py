from policyengine_uk.model_api import *


class housing_benefit_overnight_carer_has_bedroom(Variable):
    value_type = bool
    entity = Person
    label = "Housing Benefit overnight carer has use of an additional bedroom"
    documentation = (
        "Whether the carer has use of a bedroom in addition to those used by "
        "the occupiers. Supply this value directly when the room allocation "
        "is known. Otherwise, a positive num_bedrooms supplies capacity to "
        "test against the occupiers' ordinary Housing Benefit bedroom "
        "requirements. If the bedroom count is unavailable, the model "
        "assumes the arranged overnight care includes a carer's bedroom."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
        "https://assets.publishing.service.gov.uk/media/5a82f2b0ed915d74e3404604/a3-2011.pdf#page=6",
    )

    def formula(person, period, parameters):
        bedrooms = person.household("num_bedrooms", period)
        occupier_rooms = person.household.max(
            person.benunit("housing_benefit_LHA_occupier_bedrooms", period)
        )
        return (bedrooms == 0) | (bedrooms > occupier_rooms)
