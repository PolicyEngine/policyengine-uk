from policyengine_uk.model_api import *


class housing_benefit_is_jointly_liable_with_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Joint occupier liable with the Housing Benefit claimant or partner"
    documentation = (
        "An established joint-occupation and joint-liability relationship "
        "under regulation 3(2)(d) with the claimant or partner in this "
        "person's survey benefit unit. Supply the relationship before "
        "applying regulation 3(3). The model requires this fact to exclude "
        "a member under the joint-occupier rule. Household-rent liability "
        "by itself identifies neither the other party nor joint occupation."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
    )
