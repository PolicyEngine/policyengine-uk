from policyengine_uk.model_api import *


class is_care_leaver(Variable):
    value_type = bool
    entity = Person
    label = "Care leaver"
    documentation = (
        "Whether this person is a care leaver under the rules of the housing "
        "support they claim. Two tests read it, each with its own age limits "
        "(gov.dwp.LHA.care_leaver_exception): Universal Credit's shared "
        "accommodation rate (is_lha_shared_accommodation_rate_specified_renter) "
        "and Housing Benefit's (is_housing_benefit_young_individual). For "
        "Universal Credit, they were a care leaver as regulation 8 defines it "
        "before they turned 18: broadly, looked after by a local authority for "
        "at least three months since they were 14, and for some time after "
        "they turned 16. Housing Benefit lists its own routes. The main ones "
        "are a care order that ended after they turned 16 and, outside "
        "Scotland, having been accommodated by a local authority at any age as "
        "a child. Someone can meet one scheme's definition and not the "
        "other's, so set this for the scheme they claim. The person's age is tested separately. The certified "
        "datasets do not record care leavers, so there this is false for "
        "everyone and population results do not include the exception. It is "
        "separate from is_excluded_from_benefits_under_leaving_care_act (a 16- "
        "or 17-year-old's current status) and "
        "bursary_fund_16_to_19_in_care_or_care_leaver; setting one does not set "
        "the others."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/8",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/8",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
    )
