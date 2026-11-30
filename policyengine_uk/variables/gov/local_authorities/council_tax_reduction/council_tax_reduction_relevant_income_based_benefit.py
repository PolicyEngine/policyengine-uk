from policyengine_uk.model_api import *


class council_tax_reduction_relevant_income_based_benefit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Council Tax Reduction applicant or partner has an income-related benefit"
    documentation = (
        "Whether the applicant or partner receives Income Support, "
        "income-based Jobseeker's Allowance or income-related Employment and "
        "Support Allowance. The working-age schemes use this receipt flag "
        "when checking the passporting rules. Only the "
        "applicant's and partner's awards count: another member of the "
        "benefit unit, such as a non-dependent adult, who has an award of "
        "their own claims in their own right. Where the household head "
        "applies alone (council_tax_reduction_head_applies_alone), the "
        "benefit unit's awards belong to its claimant and partner, not to the "
        "head, so they do not passport her."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/4",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/9/paragraph/8",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/10/paragraph/8",
    )

    def formula(benunit, period, parameters):
        head_applies_alone = benunit("council_tax_reduction_head_applies_alone", period)
        return ~head_applies_alone & (
            add(
                benunit,
                period,
                [
                    "income_support",
                    "claimant_or_partner_jsa_income",
                    "claimant_or_partner_esa_income",
                ],
            )
            > 0
        )
