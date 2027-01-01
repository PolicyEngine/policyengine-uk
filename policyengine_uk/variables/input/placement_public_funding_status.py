from policyengine_uk.model_api import *


class PlacementPublicFundingStatus(Enum):
    UNKNOWN = "Use the usual assumption for this placement"
    FUNDED = "The authority's payments for the child end Child Benefit"
    UNFUNDED = "No such payment"


class placement_public_funding_status(Variable):
    value_type = Enum
    possible_values = PlacementPublicFundingStatus
    default_value = PlacementPublicFundingStatus.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Public funding of a foster or adoption placement for Child Benefit"
    documentation = (
        "For a foster child, enter FUNDED if the authority that placed the "
        "child pays anything towards the child's accommodation or maintenance, "
        "such as a fostering allowance (in Northern Ireland, if any public "
        "funds do). For a child placed for adoption, enter FUNDED only if the "
        "authority pays towards accommodation or maintenance under section "
        "22C(10) of the Children Act 1989 (or section 23, in the years when "
        "regulation 16(4) listed it), section 81(13) of the Social Services "
        "and Well-being (Wales) Act 2014, regulation 33 of the Looked After "
        "Children (Scotland) Regulations 2009 or Article 27 of the Children "
        "(Northern Ireland) Order 1995. An adoption allowance or other "
        "support paid under other powers doesn't count. Otherwise enter "
        "UNFUNDED. If this changes within the year, or the child would bring "
        "Child Benefit for only part of it (because they were placed with the "
        "family for some months, or left school), count the weeks in which the "
        "child would bring Child Benefit and no such payment is made. Enter "
        "UNFUNDED if those weeks are more than half the year. Otherwise enter "
        "FUNDED. Answer for every child placed with the family. The entry "
        "carries into later years: enter it again when the placement or its "
        "funding changes. UNKNOWN assumes "
        "foster placements are funded and adoption placements are not. This "
        "entry has no effect without a placement. See the Child Benefit "
        "(General) Regulations 2006, regulations 16 and 18."
    )
