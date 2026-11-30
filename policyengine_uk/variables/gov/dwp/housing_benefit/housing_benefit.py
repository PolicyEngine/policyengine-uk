from policyengine_uk.model_api import *


class housing_benefit(Variable):
    label = "Housing Benefit"
    documentation = (
        "Annual Housing Benefit for a family that would claim it. The model "
        "deducts the Housing Benefit cap reduction from the award before the "
        "cap and floors the result at zero."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    defined_for = "would_claim_housing_benefit"
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/71",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/51",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/69",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73D",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/49",
    )

    def formula(benunit, period, parameters):
        housing_benefit_entitlement = benunit("housing_benefit_pre_benefit_cap", period)
        benefit_cap_reduction = benunit("housing_benefit_benefit_cap_reduction", period)
        return max_(0, housing_benefit_entitlement - benefit_cap_reduction)
