from policyengine_uk.model_api import *


class council_tax_reduction_claims_are_joint(Variable):
    value_type = bool
    entity = Household
    label = "Families in the household claim Council Tax Reduction on their shares"
    documentation = (
        "Whether families share the household's rent or an independent "
        "joint tenant shares the liability. Each claim, joint or "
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
        shares_rent = household.any(
            person.benunit("liable_for_share_of_household_rent", period)
            & ~person.benunit("benunit_contains_household_head", period)
        )
        liable = person("council_tax_reduction_liable_person", period)
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        independent_joint_tenant = household.any(liable & ~applicant_or_partner)
        return shares_rent | independent_joint_tenant
