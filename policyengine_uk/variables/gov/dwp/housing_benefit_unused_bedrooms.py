from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, exact_weekly_pence


def has_spare_bedroom(benunit, period):
    # Only an explicit zero rules out a room. The default (-1) is unknown.
    spare = benunit.household("housing_benefit_unused_bedrooms", period) != 0
    if spare.all():
        return spare
    # In specified or temporary accommodation the model's rent limit can be too
    # low already. The law sets no maximum rent (LHA) for exempt accommodation
    # or a hostel (HB Regs 2006 reg 13C(5)(b) and (d)(ii); Northern Ireland reg
    # 14C(5)), but the model takes the LHA there too.
    accommodation = benunit("in_specified_or_temporary_accommodation", period)
    # Elsewhere zero takes the room away where the model pays the whole rent
    # limit, or where the home has the young person described below.
    # Otherwise, once income or a non-dependant reduces the award, an allowance, disregard
    # or exemption that the model leaves out may have made it too low already,
    # and losing the room could take it further from the law.
    income = exact_pence(benunit("housing_benefit_applicable_income", period))
    applicable_amount = exact_weekly_pence(
        benunit("housing_benefit_applicable_amount", period)
    )
    # The children's amounts are in the applicable amount, and they are what
    # made it too low for a family with children.
    has_child = benunit.any(
        benunit.members("is_child_or_young_person_for_housing_benefit", period)
    )
    reduced = ((income > applicable_amount) & ~has_child) | (
        benunit("housing_benefit_non_dep_deductions", period) > 0
    )
    # A looked-after young person whom the Leaving Care Act excludes has an
    # ordinary bedroom (is_care_leaver_outside_housing_benefit_family). The
    # extra room doesn't stand in for theirs, so zero means none here, whether
    # or not they are in education that counts for Child Benefit.
    person = benunit.members
    looked_after = person("is_looked_after_child", period) | person(
        "is_placed_for_adoption", period
    )
    has_own_room = benunit.any(
        looked_after & person("is_care_leaver_outside_housing_benefit_family", period)
    )
    return spare | (reduced & ~has_own_room) | accommodation


class housing_benefit_unused_bedrooms(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    default_value = -1
    label = "Bedrooms unused by Housing Benefit occupiers"
    documentation = (
        "Number of bedrooms unused by the people who occupy the dwelling "
        "for Housing Benefit foster carers and adopters. Count a room "
        "used only by a child excluded "
        "from occupation under the placement rules. Zero means none. "
        "Each entry applies for the whole tax year supplied. If use changes "
        "during the year, model each arrangement separately for its share "
        "of the year. In any year without an entry (-1), the model assumes "
        "a spare bedroom. A count of zero always leaves the extra bedroom in "
        "place in specified or temporary accommodation. It also does so "
        "wherever income above the applicable amount or a non-dependant "
        "deduction reduces the award, except in a home with a looked-after "
        "young person, or one placed for adoption, whom the Leaving Care Act "
        "excludes. With a count of zero, also enter "
        "is_excluded_from_benefits_under_leaving_care_act for a foster child "
        "of 16 or 17 whom the Act excludes, and "
        "in_specified_or_temporary_accommodation where it applies. Both "
        "default to false. Without them the award can fall below the law's: a "
        "carer of 40 in Maidstone in 2024-25 with an excluded foster child of "
        "17 and 21,000 pounds of rent gets 8,975.20 pounds, not the 10,830.04 "
        "pounds that the law gives."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )

    def formula(household, period, parameters):
        return -1
