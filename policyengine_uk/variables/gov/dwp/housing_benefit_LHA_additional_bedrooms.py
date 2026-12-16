from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_other_occupiers,
)


class housing_benefit_LHA_additional_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Additional bedrooms in the Housing Benefit size criteria"
    documentation = (
        "One additional bedroom if the claimant, partner, another occupier "
        "or a child placed with the claimant needs overnight care (see "
        "meets_lha_overnight_care_condition), and one if the claimant or "
        "partner is a qualifying parent or carer (see "
        "is_housing_benefit_qualifying_parent_or_carer): two if both. "
        "The parent or carer bedroom applies from 1 April 2013 in Great "
        "Britain and 23 January 2017 in Northern Ireland. "
        "Occupiers outside the family count for a family liable for the "
        "rent: non-dependants, boarders and lodgers and their children, "
        "including a child placed with one of them as a foster child or for "
        "adoption, but not a sharer of the rent. Where the rent is shared, a "
        "non-dependant and their children count for each joint occupier they "
        "normally reside with, as in housing_benefit_LHA_allowed_bedrooms. A "
        "child placed with the "
        "claimant or partner counts as one for whom they are a qualifying "
        "parent or carer. Before 1 April 2017 only the claimant and partner "
        "counted for overnight care. The definitions require a bedroom in "
        "the dwelling for "
        "the carer or the foster child; the model does not observe the "
        "dwelling's bedrooms and assumes there is one. Children and couples "
        "who cannot share a bedroom because of disability have their own "
        "bedrooms in the main size criteria (see "
        "housing_benefit_LHA_cannot_share_bedrooms)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/665/made",
        "https://www.legislation.gov.uk/nisr/2016/326/made",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        # HB Regs 2006 reg 13D(3A)(a)(iii): "a person (other than the
        # claimant or the claimant's partner) who occupies the claimant's
        # dwelling as their home". The model counts the occupiers of the
        # size criteria (13D(12); see housing_benefit_LHA_allowed_bedrooms):
        # for a claim by a family liable for the rent, everyone in the
        # families not liable for it (non-dependants, boarders and lodgers
        # and their children), including a child placed with one of them as
        # a foster child or for adoption, since reg 21(3) takes out only a
        # child placed with the claimant or partner. A joint tenant outside
        # the claimant's household is not counted: A21/2013 para 25 bases
        # private-sector joint tenants' size criteria on each tenant's own
        # household. A boarder's or lodger's own claim counts only their own
        # family.
        liable_family = person.benunit.any(
            person("is_liable_for_household_rent", period)
        )
        other = overnight_care & ~liable_family
        is_liable_claim = benunit.any(person("is_liable_for_household_rent", period))
        # A non-dependant counts for each joint occupier they normally reside
        # with (see housing_benefit_other_occupiers).
        others = where(
            is_liable_claim, housing_benefit_other_occupiers(benunit, period, other), 0
        )
        # Reg 13D(3A)(a)(i)-(iv): the claimant, partner, other members of the
        # family, and a child or young person for whom the claimant or
        # partner is a qualifying parent or carer. Before 1 April 2017 (SI
        # 2017/213 reg 4) only the claimant and partner.
        p = parameters(period).gov.dwp.LHA
        claimant = person("is_claimant_or_partner", period)
        own = where(
            p.overnight_care_beyond_claimant, overnight_care, overnight_care & claimant
        )
        others = others * p.overnight_care_beyond_claimant
        overnight_room = benunit.any(own) | (others > 0)
        # GB reg 13D(3A)(b) and Northern Ireland reg 14D(3A)(b).
        country = benunit.household("country", period)
        carer = p.qualifying_parent_or_carer
        carer_room = where(
            country == country.possible_values.NORTHERN_IRELAND,
            carer.northern_ireland,
            carer.great_britain,
        ) & benunit("is_housing_benefit_qualifying_parent_or_carer", period)
        # Reg 13D(3B): two additional bedrooms where both apply.
        return 1.0 * overnight_room + 1.0 * carer_room
