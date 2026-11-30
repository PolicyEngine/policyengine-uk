from policyengine_uk.model_api import *


class BSPRelationship(Enum):
    UNKNOWN = "Unknown"
    SPOUSE_OR_CIVIL_PARTNER = "Spouse or civil partner"
    COHABITING_PARTNER = "Cohabiting partner"
    OTHER = "Other relationship"


class bsp_relationship_at_death(Variable):
    value_type = Enum
    possible_values = BSPRelationship
    default_value = BSPRelationship.UNKNOWN
    entity = Person
    label = "Relationship to the deceased for Bereavement Support Payment"
    documentation = (
        "The relationship at the date of death. A cohabiting partner lived with the "
        "deceased as if married or in a civil partnership."
    )
    definition_period = ETERNITY
    reference = "https://www.legislation.gov.uk/ukpga/2014/19/section/30"
