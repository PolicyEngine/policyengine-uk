from policyengine_uk.model_api import *


class council_tax_reduction_relevant_income_based_benefit(Variable):
    value_type = bool
    entity = BenUnit
    label = "CTR claimant has an income-based passporting benefit"
    documentation = (
        "Whether the applicant or partner is on Income Support, income-based "
        "JSA or income-related ESA, which passports the working-age council "
        "tax reduction schemes to their maximum reduction. Only the "
        "applicant's and partner's awards count: another member of the "
        "benefit unit, such as a non-dependent adult, who has an award of "
        "their own claims in their own right. Where the household head "
        "applies alone (council_tax_reduction_head_applies_alone), only the "
        "head’s own benefit receipt qualifies."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2012/2886/schedule"

    def formula(benunit, period, parameters):
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        family_receives_benefit = benunit(
            "in_receipt_of_income_support_jsa_ib_or_esa_ir", period
        )
        person = benunit.members
        head_receives_benefit = benunit.any(
            person("is_resolved_household_head", period)
            & (
                person("is_on_income_support", period)
                | person("is_on_income_based_jsa", period)
                | person("is_on_income_related_esa", period)
            )
        )
        return where(head_applies_alone, head_receives_benefit, family_receives_benefit)
