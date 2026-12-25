from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._esa import (
    london_applicant_decisions,
    kingston_esa_rates,
)


class council_tax_reduction_enhanced_disability_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age CTR enhanced disability premium"
    documentation = (
        "The model includes the enhanced disability premium in a working-age "
        "Council Tax Reduction applicable amount at the single rate, or at the "
        "couple rate where either or both members of a couple meet the "
        "scheme's condition "
        "(meets_council_tax_reduction_enhanced_disability_premium_condition). "
        "In Merton, Newham and Kingston upon Thames an applicant with a "
        "supplied support decision also qualifies in covered scheme years. "
        "It pays a different premium from the legacy one "
        "(enhanced_disability_premium) in Scotland, Merton, Newham and "
        "Westminster, where the scheme counts its own awards, and in Kingston "
        "upon Thames, where the model reads is_enhanced_disabled_for_benefits "
        "with no age limit. "
        "For Kingston support decisions we use its printed rates. Otherwise "
        "the model uses Housing Benefit amounts. "
        "Scotland's and Wales's working-age awards read only whether it is "
        "payable and pay their own amounts "
        "(council_tax_reduction_working_age_adult_premiums). Both 2026-27 "
        "editions of Kingston upon Thames's scheme print £17.10 single and "
        "£24.50 couple (Sch 3 para 17(5)), and no decision the model cites "
        "sets Kingston's own 2026-27 amounts (issue #2881). Pension-age "
        "Council Tax Reduction includes no adult enhanced disability premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/14",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/part/4",
    )

    def formula(benunit, period, parameters):
        dis = parameters(period).gov.dwp.disability_premia
        person = benunit.members
        qualifies = benunit.any(
            person("is_claimant_or_partner", period)
            & person(
                "meets_council_tax_reduction_enhanced_disability_premium_condition",
                period,
            )
        )
        _, applicant_support = london_applicant_decisions(benunit, period, parameters)
        qualifies = qualifies | applicant_support
        single = benunit("is_single", period.this_year)
        couple = benunit("is_couple", period.this_year)
        weekly_amount = single * dis.enhanced_single + couple * dis.enhanced_couple
        kingston, rates = kingston_esa_rates(benunit, period, parameters)
        weekly_amount = where(
            kingston & applicant_support,
            where(couple, rates.enhanced_couple, rates.enhanced_single),
            weekly_amount,
        )
        return weekly_amount * WEEKS_IN_YEAR * qualifies
