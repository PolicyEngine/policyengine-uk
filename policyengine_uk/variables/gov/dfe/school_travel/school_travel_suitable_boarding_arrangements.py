from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelFact


class school_travel_suitable_boarding_arrangements(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelFact
    default_value = SchoolTravelFact.UNKNOWN
    entity = Person
    label = "School travel suitable boarding arrangements"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "YES, NO, UNKNOWN; only ordinary beyond-walking route."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFact.UNKNOWN)
