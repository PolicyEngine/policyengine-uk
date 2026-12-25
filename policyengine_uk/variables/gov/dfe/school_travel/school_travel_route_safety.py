from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import SchoolTravelChoice, SchoolTravelSafety


class school_travel_route_safety(SchoolTravelChoice):
    value_type = Enum
    possible_values = SchoolTravelSafety
    default_value = SchoolTravelSafety.UNKNOWN
    entity = Person
    label = "School travel route safety"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "The council's assessment of whether the child can walk to school in "
        "reasonable safety, given the nature of the routes. "
        "Use UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE if no route is "
        "reasonably safe even for an accompanied child. "
        "Use SAFE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY if the "
        "route is reasonably safe only for an accompanied child, and the council "
        "accepts that the parent has a good reason, such as a disability, for not "
        "accompanying them or making other suitable arrangements. "
        "Use SAFE_ACCOMPANIED_ROUTE if the route is reasonably safe for the child "
        "alone, or if it is reasonably safe for an accompanied child and the council "
        "has found no such reason. Use UNKNOWN if this has not been assessed."
    )

    def formula(person, period, parameters):
        return person.filled_array(SchoolTravelSafety.UNKNOWN)
