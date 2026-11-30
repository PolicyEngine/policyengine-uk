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
        "From 2021, the claimant's established limited capability for "
        "work-related activity qualifies for the working-age enhanced "
        "disability premium. The model uses Housing Benefit ESA support "
        "qualification for this route and retains the other qualifying routes."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4/2025-04-07",
    )

    def formula(benunit, period, parameters):
        return benunit("enhanced_disability_premium", period)

    def formula_2021(benunit, period, parameters):
        support = benunit.members("housing_benefit_esa_support_qualifies", period)
        qualifies = benunit.any(support & hb_claimant(benunit, period))
        p = parameters(period).gov.dwp.disability_premia
        rate = where(benunit("is_couple", period), p.enhanced_couple, p.enhanced_single)
        existing = benunit("enhanced_disability_premium", period)
        return where(qualifies & (existing == 0), rate * WEEKS_IN_YEAR, existing)
