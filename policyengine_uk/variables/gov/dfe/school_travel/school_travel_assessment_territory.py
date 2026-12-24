from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import (
    SchoolTravelChoice,
    SchoolTravelTerritory,
)


class school_travel_assessment_territory(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelTerritory
    default_value = SchoolTravelTerritory.UNKNOWN
    entity = Person
    label = "School travel assessment territory"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "ENGLAND, OTHER_TERRITORY, UNKNOWN; administrative territory of assessment."
    )

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelTerritory.UNKNOWN)
