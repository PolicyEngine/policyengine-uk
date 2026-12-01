from policyengine_uk.model_api import *


class has_housing_benefit_for_temporary_accommodation(Variable):
    value_type = bool
    entity = BenUnit
    label = "Entitled to Housing Benefit for temporary accommodation"
    documentation = (
        "Supply whether the claimant is entitled to Housing Benefit for "
        "temporary accommodation in the assessment period represented by "
        "the annual model. From 11 April 2018 this selects the lower work "
        "allowance in Great Britain even if the Universal Credit award "
        "has no housing costs element. Entitlement for specified "
        "accommodation alone does not meet this condition."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2014/1230/regulation/5A/2018-04-11"
