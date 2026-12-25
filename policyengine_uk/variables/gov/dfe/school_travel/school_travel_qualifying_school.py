from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelFact


class school_travel_qualifying_school(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelFact
    default_value = SchoolTravelFact.UNKNOWN
    entity = Person
    label = "School travel qualifying school"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "YES, NO, UNKNOWN; certified paragraph 15 school category and available suitable placement; conditional independent EHCP contexts unsupported."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelFact.UNKNOWN)
