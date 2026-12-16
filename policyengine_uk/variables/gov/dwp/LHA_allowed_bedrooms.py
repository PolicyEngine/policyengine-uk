from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    sum_by_claim,
)


def child_bedrooms(boys_under_10, boys_10_to_15, girls_under_10, girls_10_to_15):
    """The fewest bedrooms that hold children two to a room, where two
    children may share if they are of the same sex or both under 10.

    The arguments count children under 16: boys and girls under 10, and boys
    and girls aged 10 to 15.
    """
    # First, have over-10s share where possible
    over_10_rooms = (boys_10_to_15 + 1) // 2 + (girls_10_to_15 + 1) // 2
    # There may children over 10 still not sharing
    space_for_boy_under_10 = boys_10_to_15 % 2
    space_for_girl_under_10 = girls_10_to_15 % 2
    # Have those spaces filled where possible by children under 10
    left_over_boys_under_10 = max_(boys_under_10 - space_for_boy_under_10, 0)
    left_over_girls_under_10 = max_(girls_under_10 - space_for_girl_under_10, 0)
    # The remaining children must share in pairs
    under_10_rooms = (left_over_boys_under_10 + left_over_girls_under_10 + 1) // 2
    return over_10_rooms + under_10_rooms


def universal_credit_child_bedrooms(benunit, period, cannot_share=None):
    """Pair children together in the receiving claim, before and after
    reserving individual rooms under Sch 4 para 12(8)."""
    person = benunit.members
    age = person("age", period)
    male = person("is_male", period)
    own = person("is_child_or_qualifying_young_person_for_universal_credit", period)
    under_10 = age < 10
    if cannot_share is None:
        cannot_share = np.zeros_like(under_10)

    def count(group):
        return sum_by_claim(benunit, period, group & (age < 16), own)

    sharing = ~cannot_share
    return count(cannot_share) + child_bedrooms(
        count(sharing & under_10 & male),
        count(sharing & ~under_10 & male),
        count(sharing & under_10 & ~male),
        count(sharing & ~under_10 & ~male),
    )


class LHA_allowed_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "The number of bedrooms covered by LHA for the benefit unit"
    documentation = (
        "One bedroom for the renter or couple, one per other person aged "
        "16 or over in the extended benefit unit, the fewest rooms for "
        "younger children and the additional bedrooms under paragraph 12. "
        "Non-dependants and their children count in the claim identified "
        "by uc_non_dependant_claim. A foster child aged 16 or 17 outside "
        "the qualifying young person rules can count for another renter."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/10",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4A",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        young = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        own = (young & ~person("is_uc_assessed_claimant", period)) | person(
            "is_benefit_unit_non_dependant_for_universal_credit", period
        )
        rooms = sum_by_claim(benunit, period, person("age", period) >= 16, own)
        children = universal_credit_child_bedrooms(benunit, period)
        return 1 + rooms + children + benunit("LHA_additional_bedrooms", period)
