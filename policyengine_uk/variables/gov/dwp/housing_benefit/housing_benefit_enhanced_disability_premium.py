from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_esa_component import (
    hb_claimant,
)


class housing_benefit_enhanced_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Enhanced disability premium in Housing Benefit"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "The claimant's established limited capability for work-related activity "
        "qualifies alongside the other enhanced disability premium routes. "
        "For an individual claimant or for a couple or polygamous family, the "
        "premium stops when all claimants and partners have been qualifying "
        "inpatients for more than 52 weeks."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula(benunit, period, parameters):
        return benunit("enhanced_disability_premium", period)

    def formula_2021(benunit, period, parameters):
        person = benunit.members
        lcwra = person("esa_has_limited_capability_for_work_related_activity", period)
        qualifies = benunit.any(lcwra & hb_claimant(benunit, period))
        partners = person("is_claimant_or_partner", period)
        prolonged_stay = (
            person("housing_benefit_qualifying_inpatient_weeks", period) > 52
        )
        all_patients = benunit.any(partners) & ~benunit.any(partners & ~prolonged_stay)
        p = parameters(period).gov.dwp.disability_premia
        rate = where(benunit("is_couple", period), p.enhanced_couple, p.enhanced_single)
        existing = benunit("enhanced_disability_premium", period)
        premium = where(qualifies & (existing == 0), rate * WEEKS_IN_YEAR, existing)
        return where(all_patients, 0, premium)
