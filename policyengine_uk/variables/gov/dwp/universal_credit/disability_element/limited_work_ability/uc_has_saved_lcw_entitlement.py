from policyengine_uk.model_api import *


class uc_has_saved_lcw_entitlement(Variable):
    value_type = bool
    entity = Person
    label = "Has saved entitlement to the Universal Credit limited capability for work element"
    definition_period = YEAR
    documentation = (
        "Set this if the person has limited capability for work and meets "
        "the conditions to keep the element under the 2017 savings rules, "
        "including the requirements for continuous entitlement and any "
        "applicable waiting period. The award calculation applies claimant "
        "status and gives priority to the LCWRA element and to any carer "
        "element included for this claimant."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/204/schedule/2/made",
        "https://www.legislation.gov.uk/nisr/2017/146/schedule/2/made",
    )
