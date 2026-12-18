from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelSafety


class school_travel_route_safety(Variable):
    value_type = Enum
    possible_values = SchoolTravelSafety
    default_value = SchoolTravelSafety.UNKNOWN
    entity = Person
    label = "School travel route safety"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE, SAFE_ACCOMPANIED_ROUTE, UNKNOWN."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelSafety.UNKNOWN)
