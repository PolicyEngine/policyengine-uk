from policyengine_uk.model_api import *


class council_tax_reduction_relevant_income_based_benefit(Variable):
    value_type = bool
    entity = BenUnit
    label = "CTR claimant has an income-based passporting benefit"
    documentation = (
        "Whether the applicant or partner is on Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support "
        "Allowance. Working-age schemes use this flag in their passporting "
        "rules, including the decision to apply the income taper. Liability, "
        "deductions and other award conditions still apply. The flag uses "
        "the benefit unit claimant's and partner's awards and is false "
        "for a household head who applies alone."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2012/2886/schedule"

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
