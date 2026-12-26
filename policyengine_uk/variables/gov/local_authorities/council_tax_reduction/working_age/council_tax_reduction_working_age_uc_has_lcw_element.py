from policyengine_uk.model_api import *


class council_tax_reduction_working_age_uc_has_lcw_element(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit award includes the protected limited capability for work element"
    documentation = (
        "Supply this when the Universal Credit award includes a protected "
        "limited capability for work element. The Scottish working-age "
        "Council Tax Reduction earnings disregard reads the award element "
        "under the rules in force from 1 April to 19 June 2022. Later rules "
        "look for an assessment of limited capability for work. Where one "
        "member of the family holds the whole award, the element shows that "
        "they have one. That gives the £20 disregard and rules out the "
        "disability premium for a partner in hospital."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/3/paragraph/4/2022-04-01",
        "https://www.legislation.gov.uk/uksi/2017/204/schedule/2",
    )
