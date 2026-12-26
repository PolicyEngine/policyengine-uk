from policyengine_uk.model_api import *
from policyengine_uk.variables.household.demographic.country import Country


class scottish_benefit_cap_mitigation(Variable):
    label = "Scottish Discretionary Housing Payment benefit cap mitigation"
    documentation = (
        "Scenario estimate of Discretionary Housing Payment (DHP) mitigation, "
        "using the chosen take-up share of the cap reduction actually applied "
        "to Universal Credit or Housing Benefit. It does not change either "
        "award or model local authority decisions and housing-cost limits. The "
        "estimated payment inherits any caseload overcount from the benefit "
        "cap (PolicyEngine/policyengine-uk#1818)."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.gov.scot/policies/social-security/support-with-housing-costs/"
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.contrib.scotland.benefit_cap_mitigation
        if not p.in_effect:
            return benunit.empty_array()
        in_scotland = benunit.household("country", period) == Country.SCOTLAND
        reduction = benunit("benefit_cap_reduction", period)
        return where(in_scotland, reduction * p.take_up, 0)
