from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelMobility


class school_travel_mobility_assessment(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelMobility
    default_value = SchoolTravelMobility.UNKNOWN
    entity = Person
    label = "School travel mobility assessment"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "The council's assessment of whether the child can walk to school, given "
        "any special educational needs, disability or mobility problems. "
        "Use UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY if these "
        "mean the child cannot reasonably be expected to walk even if accompanied. "
        "Use ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY if "
        "these mean the child can walk only if accompanied, and the council accepts "
        "that the parent has a good reason, such as a disability, for not "
        "accompanying them or making other suitable arrangements. "
        "Use ABLE_TO_WALK if these do not stop the child walking alone, or if the "
        "child can walk accompanied and the council has found no such reason. "
        "Use UNKNOWN if this has not been assessed. A diagnosis, an Education, "
        "Health and Care plan or a benefit award does not settle the answer."
    )

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelMobility.UNKNOWN)
