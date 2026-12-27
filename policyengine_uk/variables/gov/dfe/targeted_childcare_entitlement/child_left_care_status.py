from policyengine_uk.model_api import *


class ChildLeftCareStatus(Enum):
    UNKNOWN = "Not supplied"
    YES = "Left care through a qualifying order"
    NO = "Did not leave care through a qualifying order"


class child_left_care_status(Variable):
    value_type = Enum
    possible_values = ChildLeftCareStatus
    default_value = ChildLeftCareStatus.UNKNOWN
    entity = Person
    label = "Child left local authority care through a qualifying order"
    documentation = (
        "For targeted childcare in England, enter YES if the child ceased "
        "to be looked after by a local authority in England or Wales through "
        "an adoption order, a special guardianship order or a child arrangements "
        "order specifying when or with whom the child lives. Enter YES also for "
        "a child who is still looked after, such as one placed for adoption "
        "before the order. Enter NO otherwise. "
        "If unknown, this route is assumed only for children under four in a "
        "benefit unit with a first-year adopter claimant, and where "
        "is_placed_for_adoption marks a child there, only for that child. "
        "Enter NO for siblings "
        "who did not leave care. Once made, the qualifying exit is permanent."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"
