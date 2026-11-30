from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_esa_component import (
    hb_claimant,
)


class housing_benefit_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Ordinary disability premium in Housing Benefit"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "From 2021, the model excludes the working-age ordinary disability "
        "premium if it establishes the claimant's limited capability for work "
        "through the support or saved work-related activity route."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula(benunit, period, parameters):
        return benunit("disability_premium", period)

    def formula_2021(benunit, period, parameters):
        person = benunit.members
        limited_capability = person(
            "housing_benefit_esa_support_qualifies", period
        ) | person("housing_benefit_esa_saved_activity_qualifies", period)
        claimant_has_limited_capability = benunit.any(
            hb_claimant(benunit, period) & limited_capability
        )
        return where(
            claimant_has_limited_capability,
            0,
            benunit("disability_premium", period),
        )
