from policyengine_uk.model_api import *


class uc_has_regular_and_substantial_caring_responsibilities(Variable):
    value_type = bool
    entity = Person
    label = "Has regular and substantial caring responsibilities for Universal Credit"
    documentation = (
        "Whether this person has regular and substantial caring "
        "responsibilities for a severely disabled person, as the Universal "
        "Credit Regulations define them: they satisfy the conditions for "
        "Carer's Allowance, or would but for their earnings or for living in "
        "Scotland, or they are entitled to Carer Support Payment. A person "
        "who receives full-time education does not satisfy the conditions "
        "for Carer's Allowance, so a carer "
        "(`is_carer_for_benefits`) in full-time education "
        "(`is_in_full_time_education_for_carers_allowance`) counts only where "
        "they are entitled to a carer benefit "
        "(`is_entitled_to_carer_benefit`), as a Scottish carer entitled to "
        "Carer Support Payment is. The model does not exclude a person who "
        "derives earned income from the caring (reg. 30(3), NI reg. 31(3))."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 30",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/30",
        ),
        dict(
            title="Universal Credit Regulations (Northern Ireland) 2016 reg. 31",
            href="https://www.legislation.gov.uk/nisr/2016/216/regulation/31",
        ),
        dict(
            title="Social Security Contributions and Benefits Act 1992 s. 70(3)",
            href="https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        ),
        dict(
            title="Social Security Contributions and Benefits (Northern Ireland) Act 1992 s. 70(3)",
            href="https://www.legislation.gov.uk/ukpga/1992/7/section/70",
        ),
    ]

    def formula(person, period, parameters):
        carer = person("is_carer_for_benefits", period)
        # SSCBA 1992 s. 70(3): no Carer's Allowance for a person "receiving
        # full-time education". Reg. 30(1)(a) excuses only earnings and
        # living in Scotland.
        in_full_time_education = person(
            "is_in_full_time_education_for_carers_allowance", period
        )
        if not (carer & in_full_time_education).any():
            return carer
        # Reg. 30(1)(b): entitlement to Carer Support Payment is enough. The
        # model's own Carer's Allowance entitlement is nil in full-time
        # education, so outside Scotland only a supplied carer benefit counts
        # here.
        entitled = person("is_entitled_to_carer_benefit", period)
        return carer & (~in_full_time_education | entitled)
