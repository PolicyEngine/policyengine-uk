from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)


class council_tax_reduction_claims_are_joint(Variable):
    value_type = bool
    entity = Household
    label = "Families in the household claim Council Tax Reduction on their shares"
    documentation = (
        "Whether families share the household's rent, people in more than one "
        "family are liable for the council tax, or an independent joint "
        "tenant shares the liability. Each claim, joint or "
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
        shares_rent = household.any(shares_rent_with_head(person.benunit, period))
        liable = person("council_tax_reduction_liable_person", period)
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        independent_joint_tenant = household.any(liable & ~applicant_or_partner)
        # Joint owners in separate families, supplied as liable without the
        # rent-sharing flag.
        liable_families = household.sum(
            person("is_benunit_head", period) * person.benunit.any(liable)
        )
        return shares_rent | independent_joint_tenant | (liable_families > 1)
