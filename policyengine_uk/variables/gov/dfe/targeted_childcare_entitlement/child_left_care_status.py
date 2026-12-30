from policyengine_uk.model_api import *


class ChildLeftCareStatus(Enum):
    UNKNOWN = "Not supplied"
    YES = (
        "Looked after by an authority in England or Wales now, "
        "or left its care through a qualifying order"
    )
    NO = (
        "Neither looked after by an authority in England or Wales now "
        "nor left its care through a qualifying order"
    )


class child_left_care_status(Variable):
    value_type = Enum
    possible_values = ChildLeftCareStatus
    default_value = ChildLeftCareStatus.UNKNOWN
    entity = Person
    label = "Child is or was looked after by a local authority in England or Wales"
    documentation = (
        "For targeted childcare in England. Enter YES if a local authority in "
        "England or Wales looks after the child now, which includes a child it "
        "placed for adoption until the order is made, or if the child left its "
        "care through an adoption order, a special guardianship order or a child "
        "arrangements order specifying when or with whom the child lives. Enter "
        "NO otherwise: also for a child whom only an authority in Scotland or "
        "Northern Ireland looks after, whom another agency placed for adoption "
        "without local authority care, or who left care without such an order. If unknown, a child under four counts "
        "where is_placed_for_adoption marks them, or where nobody in the benefit "
        "unit is marked and a claimant is a first-year adopter, this year or "
        "before. So enter NO for "
        "that adopter's other children if none was in care, also one born later. Once made, the "
        "qualifying exit is permanent. A child marked with "
        "is_looked_after_by_local_authority counts without an answer here."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/2147/regulation/1"
