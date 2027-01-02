from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_unused_bedrooms import (
    has_spare_bedroom,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_other_occupiers,
    occupies_dwelling_in_own_claim,
)
from policyengine_uk.variables.household.income._householder_rent import (
    joint_tenant_outside_hb_family,
)


class housing_benefit_LHA_additional_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Additional bedrooms in the Housing Benefit size criteria"
    documentation = (
        "Housing Benefit allows one extra bedroom if the claimant, partner, "
        "another occupier or a child placed with a qualifying carer needs "
        "overnight care. It allows another bedroom if the claimant or "
        "partner is a qualifying parent or carer. The carer bedroom "
        "applies from 1 April 2013 in Great Britain and 20 February 2017 "
        "in Northern Ireland. These dates also apply when the user supplies "
        "the carer's status. The model assumes a bedroom is available for "
        "the overnight carer. A qualifying parent or carer needs a spare "
        "bedroom. Housing Benefit uses housing_benefit_unused_bedrooms "
        "when supplied. Otherwise it assumes a spare bedroom. "
        "Before April 2017 only the "
        "claimant and partner counted for overnight care. For a family "
        "liable for rent, other occupiers include non-dependants, boarders, "
        "lodgers and their children, including children placed with them "
        "for fostering or adoption. A joint tenant is excluded. A "
        "non-dependant and their children count for each joint tenant they "
        "normally live with. Housing Benefit separately counts bedrooms "
        "for children and couples who cannot share because of disability."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/665/made",
        "https://www.legislation.gov.uk/nisr/2016/326/made",
        "https://www.legislation.gov.uk/nisr/2016/432/regulation/7/made",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # Reg 13D(3A)(a)(iii) counts someone who occupies the dwelling as
        # their home.
        overnight_care = person("meets_lha_overnight_care_condition", period)
        own_care = overnight_care & occupies_dwelling_in_own_claim(person, period)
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
        other = overnight_care & ~liable_family & ~lives_elsewhere(person, period)
        is_liable_claim = benunit.any(person("is_liable_for_household_rent", period))
        # A non-dependant counts for each joint occupier they normally reside
        # with (see housing_benefit_other_occupiers).
        others = where(
            is_liable_claim, housing_benefit_other_occupiers(benunit, period, other), 0
        )
        # Reg 13D(3A)(a)(i)-(iv): the claimant, partner, other members of the
        # family, and a child or young person for whom the claimant or
        # partner is a qualifying parent or carer. Before 1 April 2017 (SI
        # 2017/213 reg 4), or 20 April 2017 in Northern Ireland (SR 2017/70
        # reg 2(4)(b)), only the claimant and partner.
        p = parameters(period).gov.dwp.LHA
        claimant = person("is_claimant_or_partner", period)
        placed = person("is_placed_child_or_young_person_for_housing_benefit", period)
        # A placement establishes the placement route itself. A supplied
        # qualification for a different family can default this one to false,
        # so check the bedroom condition directly for the placed child.
        spare = has_spare_bedroom(benunit, period, parameters)
        qualifying = benunit("is_housing_benefit_qualifying_parent_or_carer", period)
        own = where(
            p.overnight_care_beyond_claimant,
            own_care
            & ~joint_tenant_outside_hb_family(person, period)
            & (~placed | benunit.project(spare)),
            own_care & claimant,
        )
        others = others * p.overnight_care_beyond_claimant
        overnight_room = benunit.any(own) | (others > 0)
        # GB reg 13D(3A)(b) and Northern Ireland reg 14D(3A)(b).
        country = benunit.household("country", period)
        carer = p.qualifying_parent_or_carer
        carer_room = (
            where(
                country == country.possible_values.NORTHERN_IRELAND,
                carer.northern_ireland,
                carer.great_britain,
            )
            & qualifying
            & spare
        )
        # Reg 13D(3B): two additional bedrooms where both apply.
        return 1.0 * overnight_room + 1.0 * carer_room
