from policyengine_uk.model_api import *


class PlacementPublicFundingStatus(Enum):
    UNKNOWN = "Use the usual assumption for this placement"
    FUNDED = "Public funds meet some or all of the cost"
    UNFUNDED = "No public funds meet the cost"


class placement_public_funding_status(Variable):
    value_type = Enum
    possible_values = PlacementPublicFundingStatus
    default_value = PlacementPublicFundingStatus.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Public funding of a foster or adoption placement for Child Benefit"
    documentation = (
        "For a foster child, enter FUNDED if public funds bear any of the "
        "accommodation cost. For a child placed for adoption, enter FUNDED "
        "if the authority pays anything towards accommodation or maintenance. "
        "Enter UNFUNDED for no such payment. UNKNOWN assumes foster placements "
        "are funded and adoption placements are unfunded. This entry has no "
        "effect without a placement. See the Child Benefit (General) "
        "Regulations 2006, regulations 16(4) and 18."
    )
