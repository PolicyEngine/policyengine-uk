from policyengine_uk.model_api import *


class YoungCarerGrantBar(Enum):
    UNKNOWN = "Use annual carer benefit information"
    CLEAR = "Neither relevant receipt nor a claim covering application day"
    RECEIPT = "Receipt during the relevant period"
    CLAIM = "Claim covering application day without a finding of ineligibility"


class young_carer_grant_carer_benefit_bar(Variable):
    value_type = Enum
    possible_values = YoungCarerGrantBar
    default_value = YoungCarerGrantBar.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Carer benefit exclusion for Young Carer Grant"
    documentation = (
        "For Carer's Allowance or Carer Support Payment, report receipt during "
        "the preceding 13 weeks or on application day. Before 19 November 2023 "
        "only receipt on application day for the same care counted. A claim "
        "covering application day also bars payment unless already found "
        "ineligible for that day. Use CLEAR only when both bars are absent, "
        "including when payment ended before the relevant period. UNKNOWN "
        "uses annual entitlement or payment as a proxy for either bar, so it "
        "takes no other claim to be open. Enter CLAIM if one is open on every "
        "day of the year on which the carer could apply; a claim refused "
        "earlier in the year doesn't bar the grant. The answer applies only "
        "to the year it is entered for."
    )
    reference = (
        "https://www.legislation.gov.uk/ssi/2019/324/regulation/7",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/1/paragraph/11",
    )
