from policyengine_uk.model_api import *


class is_housing_benefit_qualifying_parent_or_carer(Variable):
    value_type = bool
    entity = BenUnit
    label = "Housing Benefit claimant or partner is a qualifying parent or carer"
    documentation = (
        "The claimant or partner has a child or young person placed with "
        "them for fostering or adoption "
        "(is_child_or_young_person_placed_with_family), or is an approved "
        "foster parent without a placement for at most 52 weeks "
        "(is_housing_benefit_approved_foster_parent_without_placement). "
        "Both routes require a bedroom beyond those the people in the "
        "dwelling use. Enter housing_benefit_unused_bedrooms for either "
        "route, including zero if none are spare. If omitted, a spare "
        "bedroom is assumed. Housing Benefit applies "
        "the dates for the extra bedroom and the young individual exemption "
        "separately."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/19",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        # HB Regs 2006 reg 2(1), "qualifying parent or carer", (a): a child
        # or young person placed with them as mentioned in reg 21(3)
        # (Northern Ireland reg 19(3)).
        placed = person("is_child_or_young_person_placed_with_family", period)
        # (b): an approved foster parent with no placement for at most 52
        # weeks.
        between_placements = person("is_claimant_or_partner", period) & person(
            "is_housing_benefit_approved_foster_parent_without_placement", period
        )
        # The opening words need a bedroom "additional to those used by the
        # persons who occupy the dwelling".
        unused = benunit.household("housing_benefit_unused_bedrooms", period)
        # The default (-1) preserves qualification when use is unknown.
        spare_bedroom = unused != 0
        return benunit.any(placed | between_placements) & spare_bedroom
