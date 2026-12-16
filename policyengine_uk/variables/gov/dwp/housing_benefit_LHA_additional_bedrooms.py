from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_LHA_allowed_bedrooms import (
    housing_benefit_occupiers_total,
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
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        overnight_care = person("meets_lha_overnight_care_condition", period)
        # HB reg 13D(3A)(a)(i)-(iv). From April 2017 include all occupiers
        # and children placed with the claimant, who have no ordinary room.
        p = parameters(period).gov.dwp.LHA
        occupiers_total = housing_benefit_occupiers_total(benunit, period)
        placed = person("is_child_or_young_person_placed_with_family", period)
        overnight_room = where(
            p.overnight_care_beyond_claimant,
            (occupiers_total(overnight_care) > 0)
            | benunit.any(placed & overnight_care),
            benunit.any(person("is_claimant_or_partner", period) & overnight_care),
        )
        # Reg 13D(3A)(b).
        carer_room = benunit("is_housing_benefit_qualifying_parent_or_carer", period)
        # Reg 13D(3B): two additional bedrooms where both apply.
        return 1.0 * overnight_room + 1.0 * carer_room
