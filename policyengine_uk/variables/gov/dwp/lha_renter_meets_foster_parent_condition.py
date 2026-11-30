from policyengine_uk.model_api import *


class lha_renter_meets_foster_parent_condition(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit renter meets the foster parent condition"
    documentation = (
        "The model checks for a foster child in the benefit unit (see "
        "is_lha_foster_child). It also reads is_placed_for_adoption for "
        "members under 18. In the adoption check it excludes the "
        "claimant, partner and children placed with a foster parent or "
        "close relative. The flag also applies when a claimant or partner "
        "has is_approved_foster_parent_without_placement, which records "
        "the statutory 12-month window after approval or the last placement. "
        "This flag feeds the additional-bedroom calculation and the "
        "shared-accommodation exception."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/29",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/89",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/11",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        # UC Regs 2013 reg 2, "foster parent": a person with whom a child
        # (under 18) is placed under the care planning regulations. Sch 4
        # para 12(4)(b): an adopter with whom a child is placed for adoption,
        # where "adopter" (reg 2, reg 89(3)(a)) excludes a foster parent or
        # close relative of the child.
        age_limit = parameters(
            period
        ).household.demographic.looked_after_child_age_limit
        placed_for_adoption = (
            person("is_placed_for_adoption", period)
            & ~person("adopter_is_foster_parent_or_close_relative", period)
            & (person("age", period) < age_limit)
            & ~claimant_or_partner
        )
        placed = person("is_lha_foster_child", period) | placed_for_adoption
        # UC Regs 2013 Sch 4 para 12(4)(a)-(b) and (5).
        between_placements = claimant_or_partner & person(
            "is_approved_foster_parent_without_placement", period
        )
        return benunit.any(placed | between_placements)
