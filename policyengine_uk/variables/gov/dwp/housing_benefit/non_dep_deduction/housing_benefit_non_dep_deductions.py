from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_weekly_pence
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    housing_benefit_deductions_by_share,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_has_non_dependant import (
    housing_benefit_non_dependants,
)


class housing_benefit_non_dep_deductions(Variable):
    value_type = float
    entity = BenUnit
    label = "non-dependent deductions"
    documentation = (
        "Deductions for the non-dependants residing with the claimant: "
        "members of other families of the household who are not liable for "
        "rent, and members of a family liable for the rent who are not its "
        "claimant, partner or a child or young person. One deduction for "
        "each non-dependant couple, the higher of the two members' amounts, "
        "and one for each other non-dependant. The council apportions each "
        "between the joint occupiers the non-dependant normally resides with "
        "by their shares of the rent. The residence input also applies "
        "within a joint tenant's benefit unit. A tenant paying the head "
        "commercially bears no deduction for the head's household. A "
        "family on a separate tenancy bears its own non-dependants' "
        "deductions. Round each occupier's share of each weekly deduction "
        "to the nearest penny (half up) before adding them. "
        "An occupier bearing a whole deduction pays it unrounded. An exempt "
        "claimant or partner incurs no deduction. A boarder or lodger bears "
        "none, even for a non-dependant in "
        "its own benefit unit, such as an adult son who pays nothing. He "
        "normally resides with the lodger as well as the householder, and we "
        "know of no regulation or decision that settles whether reg 74(5) "
        "would split his deduction between them, or whether the lodger alone "
        "would bear it, since HBGM C1 para 1.185 leaves the household of a "
        "commercial payer out of the householder's non-dependants. The model "
        "charges the householder, as it does when the survey puts him in a "
        "benefit unit of his own. PolicyEngine UK issue 2894 tracks the "
        "question."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/12",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/80",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/72",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/53",
        "https://www.legislation.gov.uk/uksi/1987/1971/regulation/3/made",
        "https://assets.publishing.service.gov.uk/media/5a7ce2b840f0b6629523c64c/hbgm-a5-calculating-benefit.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7bac56e5274a7202e18aeb/hbgm-a4-eligible-rent.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7b97bc40f0b645ba3c550e/hbgm-c1-aggregation-of-needs.pdf",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf",
    )

    def formula(benunit, period, parameters):
        # The council deducts for non-dependants residing with the claimant
        # (HB Regs 2006 reg 74; HB (SPC) Regs 2006 reg 55).
        # For a couple the council deducts once,
        # the higher amount (reg 74(3)). For a non-dependant of more than one joint
        # occupier, the council apportions the deduction by their shares of the
        # payments (reg 74(5); SPC reg 55(5)), so each family liable for the
        # household's rent bears its share; a boarder or lodger bears none of it.
        # For one who resides with only one joint occupier, the council takes
        # the whole deduction from that occupier (HB Guidance Manual A5 para
        # 5.622). Residence follows non_dependant_normally_resides_with.
        person = benunit.members
        deductions = (
            exact_weekly_pence(
                person("household_benefits_individual_non_dep_deduction", period)
            )
            / 100
        )
        shared, commercial = housing_benefit_non_dependants(person, period)
        couple = person("is_claimant_or_partner", period)
        one_partner = couple & (
            person.get_rank(
                person.benunit, person.benunit.members_position, condition=couple
            )
            == 0
        )

        def one_deduction_per_couple(amounts):
            # A couple pays one deduction, the higher (reg 74(3)): keep it on
            # one partner. Other members' deductions must stay separate for
            # rounding.
            higher = benunit.project(benunit.max(amounts * couple))
            return where(couple, one_partner * higher, amounts)

        counted = one_deduction_per_couple(deductions * shared)
        # Only the increase in a couple's maximum belongs exclusively to
        # the other tenants. A partner can already be a shared non-dependant.
        other_only = one_deduction_per_couple(deductions * (shared | commercial))
        other_only = other_only - counted
        from_joint_occupiers = housing_benefit_deductions_by_share(
            benunit, period, counted, other_only
        )
        # HB regs 3(4) and 74(5). A family with a tenancy of its own
        # bears the whole deduction for its own non-dependants. A boarder
        # or lodger paying only the householder has no separate tenancy.
        separate_tenancy = (
            benunit("benunit_is_liable_for_household_rent", period)
            & ~benunit.any(person("is_liable_for_household_rent", period))
            & (benunit("share_of_household_rent", period) == 0)
        )
        own = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        total = where(
            separate_tenancy, benunit.sum(deductions * own), from_joint_occupiers
        )
        claimant_exempt = benunit(
            "housing_benefit_non_dep_deductions_claimant_exempt", period
        )
        return where(claimant_exempt, 0, total)
