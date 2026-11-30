from policyengine_uk.model_api import *


class meets_targeted_childcare_nrpf_criteria(Variable):
    value_type = bool
    entity = BenUnit
    label = "Family meets the targeted childcare no-recourse criteria"
    documentation = (
        "Whether the family qualifies for targeted childcare under DfE "
        "guidance for families with no recourse to public funds. Supply the "
        "result of applying the guidance's immigration, household income "
        "and capital conditions."
    )
    definition_period = YEAR
    reference = (
        "https://www.gov.uk/government/publications/"
        "early-years-entitlements-for-foster-children-and-nrpf-families/"
        "early-learning-for-2-year-olds-for-families-with-no-recourse-to-public-funds-assessing-eligibility"
    )
