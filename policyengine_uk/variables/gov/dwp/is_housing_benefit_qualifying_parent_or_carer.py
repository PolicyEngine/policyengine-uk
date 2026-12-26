from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import child_bedrooms


def bedrooms_used_by_occupiers(benunit, period, placed):
    """The bedrooms the people in the dwelling use, for each family's claim.

    Without an assessed count, take a couple to share a bedroom,
    and children under 16 to share as the size criteria pair them (HB Regs
    2006 reg 13D(3)). Everyone else has their own. ``placed`` marks the
    children placed with the family itself, who don't occupy its dwelling
    (reg 21(3))."""
    person = benunit.members

    def occupiers(values):
        in_dwelling = benunit.max(person.household.sum(values))
        return in_dwelling - benunit.sum(values * placed)

    claimant_or_partner = person("is_claimant_or_partner", period)
    age = person("age", period)
    male = person("is_male", period)
    couple = (
        claimant_or_partner
        & person.benunit("is_couple", period)
        & (person.benunit.sum(claimant_or_partner) == 2)
    )
    child = (age < 16) & ~claimant_or_partner
    under_10 = age < 10
    return (
        occupiers(~child)
        - occupiers(couple) / 2
        + child_bedrooms(
            occupiers(child & under_10 & male),
            occupiers(child & ~under_10 & male),
            occupiers(child & under_10 & ~male),
            occupiers(child & ~under_10 & ~male),
        )
    )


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
        "route, including zero if none are spare. Otherwise the model "
        "takes a couple to share a bedroom, children under 16 to share as the "
        "size criteria pair them, and everyone else to have their own. A child "
        "placed with this family is left out, so the child's own bedroom "
        "meets the condition. Where num_bedrooms is 0 (not reported), the "
        "model assumes there is a spare bedroom. Housing Benefit applies "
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
        bedrooms = benunit.household("num_bedrooms", period)
        used = bedrooms_used_by_occupiers(benunit, period, placed)
        unused = benunit.household("housing_benefit_unused_bedrooms", period)
        spare_bedroom = where(
            unused >= 0, unused > 0, (bedrooms <= 0) | (bedrooms > used)
        )
        return benunit.any(placed | between_placements) & spare_bedroom
