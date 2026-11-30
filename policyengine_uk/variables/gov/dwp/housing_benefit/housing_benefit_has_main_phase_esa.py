from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_esa_component import (
    hb_claimant,
)


class housing_benefit_has_main_phase_esa(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit claimant entitled to main-phase ESA"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether the Housing Benefit claimant personally qualifies for the "
        "main-phase ESA allowance. From 2021 the model uses the claimant's "
        "Housing Benefit ESA support qualification or work-related activity "
        "group membership. Supply the result directly for converted ESA, "
        "including entitlement that would continue without the time limit."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/1A",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/part/I",
    )

    def formula_2021(benunit, period, parameters):
        person = benunit.members
        main_phase = person("housing_benefit_esa_support_qualifies", period) | person(
            "housing_benefit_esa_work_related_activity_group", period
        )
        return benunit.any(hb_claimant(benunit, period) & main_phase)
