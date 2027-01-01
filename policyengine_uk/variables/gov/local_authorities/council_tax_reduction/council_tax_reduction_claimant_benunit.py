from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import (
    is_student_excluded_from_council_tax_reduction,
)
from policyengine_uk.variables.household.consumption.rent.liable_for_share_of_household_rent import (
    shares_rent_with_head,
)


class council_tax_reduction_claimant_benunit(Variable):
    value_type = bool
    entity = BenUnit
    label = "Family claims Council Tax Reduction for the household"
    documentation = (
        "Whether this family can claim Council Tax Reduction on the "
        "household's council tax. Every class of person entitled to a "
        "reduction is limited to people liable to pay the council tax, and "
        "liability goes to the resident (aged 18 or over) with the greatest "
        "interest in the dwelling, jointly where several hold the same "
        "interest. The model takes the household head (the household "
        "reference person, a householder in whose name the accommodation is "
        "owned or rented) as that resident, and families liable for a share "
        "of the household's rent as jointly liable with the head's family. "
        "Each benefit unit can claim through a liable applicant or "
        "partner aged 18 or over. Explicit liability through "
        "council_tax_reduction_liable_person identifies independent joint "
        "tenants and joint owners in separate families. The scheme’s student "
        "exclusion applies to the applicant and partner when families share "
        "the rent or council tax liability. A rent sharer can be too young "
        "to share council tax liability. The model does not identify "
        "dwellings where a non-resident owner is liable."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/13A",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/75",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/99",
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1A/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/16",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/75",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/21",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/22",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/23",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/24",
        "https://www.legislation.gov.uk/wsi/2013/3029/regulation/25",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/13",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/14",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        liable = person("council_tax_reduction_liable_person", period)
        # Merton para 75(1) and Default Scheme para 75(1). A family can
        # share the rent even if none of its members is liable for council tax.
        shared_home = person.household.any(
            shares_rent_with_head(person.benunit, period)
        ) | person.household("council_tax_reduction_claims_are_joint", period)
        excluded_student = shared_home & is_student_excluded_from_council_tax_reduction(
            person, period
        )
        applicant_or_partner = person(
            "is_council_tax_reduction_applicant_or_partner", period
        )
        # A reported NI rates claim can belong to a joint owner without rent.
        return benunit.any(liable & applicant_or_partner & ~excluded_student) | (
            benunit("domestic_rates_support_removed", period) > 0
        )
