from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelMeasure


class school_travel_road_distance(SchoolTravelMeasure):
    value_type = float
    entity = Person
    label = "School travel road distance"
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    unit = "mile"
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "Native road-only miles for extended upper limits; -1 missing; finite>=0 valid; other negative/nonfinite invalid."

    def formula(person, period, parameters):
        return person.filled_array(-1)
