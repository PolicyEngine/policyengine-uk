from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelMobility


class school_travel_mobility_assessment(Variable):
    value_type = Enum
    possible_values = SchoolTravelMobility
    default_value = SchoolTravelMobility.UNKNOWN
    entity = Person
    label = "School travel mobility assessment"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY, ABLE_TO_WALK, UNKNOWN; assessed cause and ability fact, not diagnosis/EHCP/benefit award."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelMobility.UNKNOWN)
