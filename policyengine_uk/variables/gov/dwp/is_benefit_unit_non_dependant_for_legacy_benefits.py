from policyengine_uk.model_api import *


class is_benefit_unit_non_dependant_for_legacy_benefits(Variable):
    value_type = bool
    entity = Person
    label = "Non-dependant within the benefit unit for Housing Benefit"
    documentation = (
        "A member of the benefit unit who is neither the claimant or partner "
        "nor a child or young person: someone aged 16 or over who is not a "
        "Child Benefit qualifying young person. The benefit unit follows the "
        "survey's family, which can include an adult child or a 16 to 19 year "
        "old who is not a qualifying young person. For Housing Benefit, "
        "they live with the claimant outside the claimant's statutory family "
        "(SSCBA 1992 s.137(1)). The claimant's child or qualifying young "
        "person belongs to their family. A local authority's placement with "
        "the claimant excludes the child from non-dependant status. For rent "
        "liability, HB and HB (SPC) reg 3(2)(d) exclude a joint occupier "
        "liable with the claimant or partner, subject to reg 3(3). The "
        "formula uses person-level household-rent liability "
        "(is_liable_for_household_rent) as a proxy. Under reg 3(2)(e), it "
        "also excludes members who pay the householder for their own "
        "occupation as boarders or lodgers (pays_rent_to_householder). "
        "Council Tax Reduction reads "
        "is_benefit_unit_non_dependant_for_council_tax_reduction."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/ukpga/1992/4/section/137",
    )

    def formula(person, period, parameters):
        # HB Regs 2006 and HB (SPC) Regs 2006 reg 3(2)(a), (c) with regs 19
        # and 21(3).
        claimant_or_partner = person("is_claimant_or_partner", period)
        child_or_young_person = person(
            "is_child_or_qualifying_young_person_for_child_benefit", period
        )
        # Reg 3(2)(d)-(e): use household-rent liability as a proxy for
        # joint liability and check whether the member pays the householder.
        liable_for_household_rent = person("is_liable_for_household_rent", period)
        pays_householder = person("pays_rent_to_householder", period)
        return (
            ~claimant_or_partner
            & ~child_or_young_person
            & ~liable_for_household_rent
            & ~pays_householder
        )
