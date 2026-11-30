from policyengine_uk.model_api import *


class housing_benefit_additional_spouse_allowance(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit personal allowance for additional spouses"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Each claimant-or-partner role beyond the first two represents an "
        "additional spouse living with the claimant in a polygamous marriage. "
        "Users must supply these roles. From 2021, each additional spouse "
        "adds the difference between the older working-age couple and single "
        "rates, or the applicable pension-age additional spouse rate."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/23/2025-04-07",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/2025-04-07",
        "https://www.legislation.gov.uk/uksi/2021/188/regulation/2/made",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4/2025-04-07",
    )

    def formula_2021(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.allowances
        additional_spouses = max_(
            benunit.sum(benunit.members("is_claimant_or_partner", period)) - 2, 0
        )
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        protected = benunit(
            "housing_benefit_attained_pension_age_before_cutoff", period
        )
        pension_age_rate = where(
            protected, p.additional_spouse.aged, p.additional_spouse.aged_from_cutoff
        )
        working_age_rate = p.couple.older - p.single.older
        return (
            additional_spouses
            * where(pension_age, pension_age_rate, working_age_rate)
            * WEEKS_IN_YEAR
        )
