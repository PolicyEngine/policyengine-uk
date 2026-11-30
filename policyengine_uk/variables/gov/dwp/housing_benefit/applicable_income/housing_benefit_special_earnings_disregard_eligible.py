from policyengine_uk.model_api import *


class housing_benefit_special_earnings_disregard_eligible(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    default_value = False
    label = "Qualifies for the full Housing Benefit special earnings disregard"
    documentation = (
        "Whether the special rate applies to combined earnings under the "
        "working-age disability or ESA rules or the pension-age disability and carer "
        "rules. A pre-assessed input can cover protected pension-age or other "
        "full-amount cases. The selected standard amount applies the specific "
        "carer and occupational allocations where this full rate does not apply."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        member = person("is_claimant_or_partner", period)
        working = (
            (benunit("disability_premium", period) > 0)
            | (benunit("severe_disability_premium", period) > 0)
            | benunit.any(
                member & person("housing_benefit_esa_earnings_disregard_group", period)
            )
        )
        # A family award establishes the WTC limb for the standard deduction.
        wtc_condition = (benunit("working_tax_credit", period) > 0) & (
            add(
                benunit,
                period,
                ["WTC_disabled_element", "WTC_severely_disabled_element"],
            )
            > 0
        )
        pension = (
            benunit.any(
                member
                & person(
                    "housing_benefit_pension_age_disability_earnings_condition", period
                )
            )
            | wtc_condition
            | (benunit("carer_premium", period) > 0)
        )
        return where(
            benunit("housing_benefit_pension_age_regulations_apply", period),
            pension,
            working,
        )
