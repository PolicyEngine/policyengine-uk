from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelMeasure


class school_travel_walking_distance(SchoolTravelMeasure):
    value_type = float
    entity = Person
    label = "School travel walking distance"
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    unit = "mile"
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "Assessed walking-route distance in miles. If any reasonably safe accompanied route exists, record the shortest one, even if it is over the limit. Record the unsafe route's length only if there is no safe route. Distance alone does not certify safety. Report safety and absence of a safe alternative separately. Use -1 when the relevant distance has not been assessed."

    def formula(person, period, parameters):
        return person.filled_array(-1)
