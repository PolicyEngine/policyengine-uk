from policyengine_uk.model_api import *


class council_tax_reduction_claims_are_joint(Variable):
    value_type = bool
    entity = Household
    label = "Families in the household claim Council Tax Reduction on their shares"
    documentation = (
        "Whether people in more than one family are liable for the council "
        "tax or someone outside the applicant and partner shares the "
        "liability. Each claim, joint or "
        "not, is assessed on the applicant's own family: its scheme "
        "(council_tax_reduction_pensioner) and its exemption from "
        "non-dependant deductions "
        "(council_tax_reduction_applicant_has_non_dep_exemption)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
    )

    def formula(household, period, parameters):
        person = household.members
        liable = person("council_tax_reduction_liable_person", period)
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        independent_joint_tenant = household.any(liable & ~applicant_or_partner)
        # Merton para 29(3)-(4) and SI 2012/2885 Sch 1 para 7(3)-(4)
        # cover joint owners as well as joint tenants.
        liable_families = household.sum(
            person("is_benunit_head", period) * person.benunit.any(liable)
        )
        return independent_joint_tenant | (liable_families > 1)
