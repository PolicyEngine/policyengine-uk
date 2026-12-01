from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    apportioned_non_dependant_deductions,
    outside_joint_occupiers,
    resides_with_every_joint_occupier,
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
        "by their shares of the rent. The input "
        "non_dependant_normally_resides_with specifies which joint occupiers "
        "host each benefit unit's non-dependants, with all joint occupiers "
        "as the default. One who resides with only one joint occupier "
        "is deducted in full from that occupier. None if the claimant or "
        "partner is "
        "exempt. A boarder or lodger bears none, even for a non-dependant in "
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
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/55",
        "https://www.legislation.gov.uk/uksi/1987/1971/regulation/3/made",
        "https://assets.publishing.service.gov.uk/media/5a7ce2b840f0b6629523c64c/hbgm-a5-calculating-benefit.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7bac56e5274a7202e18aeb/hbgm-a4-eligible-rent.pdf",
        "https://assets.publishing.service.gov.uk/media/5a7b97bc40f0b645ba3c550e/hbgm-c1-aggregation-of-needs.pdf",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf",
    )

    def formula(benunit, period, parameters):
        # The council deducts for non-dependants residing with the claimant
        # (HB Regs 2006 reg 74; HB (SPC) Regs 2006 reg 55). Joint occupiers,
        # boarders, lodgers and the landlord's household are not
        # non-dependants (reg 3(2)(d)-(e), 3(4)). For a couple the council deducts once,
        # the higher amount (reg 74(3)). For a non-dependant of more than one joint
        # occupier, the council apportions the deduction by their shares of the
        # payments (reg 74(5); SPC reg 55(5)), so each family liable for the
        # household's rent bears its share; a boarder or lodger bears none of it.
        # For one who resides with only one joint occupier, the council takes
        # the whole deduction from that occupier (HB Guidance Manual A5 para
        # 5.622).
        # A family bearing a share is a joint occupier, never another family's
        # non-dependant, even where the rent is nil and so the family is not
        # benunit_is_rent_liable; nor is the household head's family or a
        # sharer's, whatever share it has or is given (reg 3(2)(a), (d)).
        person = benunit.members
        deductions = person("household_benefits_individual_non_dep_deduction", period)
        in_joint_occupier_family = person.benunit("share_of_household_rent", period) > 0
        outside = outside_joint_occupiers(benunit, period)
        other_family = (
            person("is_non_dependant_of_household_head", period)
            & ~in_joint_occupier_family
            & outside
        )
        # A member of a rent-liable family who is not in its claimant's
        # family under reg 3(2)(a) and (c) is a non-dependant too. That takes
        # in a boarder's or lodger's adult son, whom other_family also counts:
        # what a family pays the householder makes it rent-liable here.
        in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        rent_liable = person.benunit("benunit_is_rent_liable", period)
        own_family = in_unit & (~other_family | rent_liable)
        # Allocate the deduction among the joint occupiers with whom the person
        # normally resides. See non_dependant_normally_resides_with for the
        # model's defaults.
        eligible_deductions = deductions * (other_family | own_family)
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Keep one amount per legal deduction. For a couple, retain the
        # higher amount once (reg 74(3)).
        higher_of_couple = (
            person.get_rank(
                person.benunit, -eligible_deductions, condition=claimant_or_partner
            )
            == 0
        )
        counted = eligible_deductions * (~claimant_or_partner | higher_of_couple)
        share = benunit("share_of_household_rent", period)
        # Allocate deductions for non-dependants of every joint occupier
        # using the household rent shares.
        every = resides_with_every_joint_occupier(benunit, period)
        of_every_joint_occupier = share * benunit.max(
            person.household.sum(counted * every)
        )
        # One who resides with only some of the joint occupiers: between
        # those, by their shares of the rent among themselves.
        of_some_joint_occupiers = apportioned_non_dependant_deductions(
            benunit, period, counted, equally=False
        )
        from_joint_occupiers = of_every_joint_occupier + of_some_joint_occupiers
        # A boarder or lodger, with no share of the rent, bears none, even
        # for a non-dependant in its own benefit unit (see the documentation).
        claimant_exempt = benunit(
            "housing_benefit_non_dep_deductions_claimant_exempt", period
        )
        return where(claimant_exempt, 0, from_joint_occupiers)
