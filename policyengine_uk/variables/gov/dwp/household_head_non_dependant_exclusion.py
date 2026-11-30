from policyengine_uk.model_api import *


class HouseholdHeadNonDependantExclusion(Enum):
    USE_HOUSEHOLD_HEAD_PROXY = (
        "Use household head status when the arrangement is unknown"
    )
    NEITHER_SCHEME = "Neither scheme excludes the household head"
    BOTH_SCHEMES = "Both schemes exclude the household head"
    HOUSING_BENEFIT_ONLY = "Only Housing Benefit excludes the household head"
    UNIVERSAL_CREDIT_ONLY = "Only Universal Credit excludes the household head"


class household_head_non_dependant_exclusion(Variable):
    value_type = Enum
    possible_values = HouseholdHeadNonDependantExclusion
    default_value = HouseholdHeadNonDependantExclusion.USE_HOUSEHOLD_HEAD_PROXY
    entity = Person
    definition_period = YEAR
    label = "Schemes that exclude the household head as a non-dependant"
    documentation = (
        "An input on the resolved household head for the claimant in the same "
        "model benefit unit. Use it to record which schemes exclude the head "
        "given the actual liability, ownership or letting arrangement. "
        "For example, both schemes can exclude a commercial landlord, and "
        "Housing Benefit can exclude a co-owner where the Universal Credit "
        "commercial exclusions do not apply. The default treats household "
        "head status as a proxy for the exclusion when the arrangement is "
        "unknown."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/3",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/3",
    )
