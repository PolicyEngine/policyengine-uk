from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelContext


class school_travel_assessment_context(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelContext
    default_value = SchoolTravelContext.UNKNOWN
    entity = Person
    label = "School travel assessment context"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = "REGISTERED_SINGLE_NEW_ASSESSMENT, ALTERNATIVE_PROVISION, TEMPORARY_EXCLUSION, DUAL_REGISTRATION, CONDITIONAL_EHCP, CONTINUED_PROTECTED, DISCRETIONARY, OTHER, UNKNOWN."

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelContext.UNKNOWN)
