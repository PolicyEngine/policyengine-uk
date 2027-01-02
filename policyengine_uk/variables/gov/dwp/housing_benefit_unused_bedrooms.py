from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, exact_weekly_pence
from policyengine_uk.utils.supplied_inputs import stored_as_input
from policyengine_uk.variables.gov.dwp.housing_benefit.entitlement.housing_benefit_entitlement import (
    _applicable_amount_too_low,
    _earnings_disregard_too_low,
)


def has_spare_bedroom(benunit, period, parameters):
    # Only an explicit zero rules out a room. The default (-1) is unknown.
    spare = benunit.household("housing_benefit_unused_bedrooms", period) != 0
    if spare.all():
        return spare
    # In specified or temporary accommodation the model's rent limit can be too
    # low already. The law sets no maximum rent (LHA) for exempt accommodation
    # or a hostel (HB Regs 2006 reg 13C(5)(b) and (d)(ii); Northern Ireland reg
    # 14C(5)), but the model takes the LHA there too.
    accommodation = benunit("in_specified_or_temporary_accommodation", period)
    # Regs 2(1) and 13D require a room even when income reduces the award.
    # Keep the existing protection only for a shortfall the model can identify.
    income = exact_pence(benunit("housing_benefit_applicable_income", period))
    applicable_amount = exact_weekly_pence(
        benunit("housing_benefit_applicable_amount", period)
    )
    shortfall = income > applicable_amount
    if shortfall.any():
        shortfall = shortfall & (
            _applicable_amount_too_low(benunit, period, parameters)
            | _earnings_disregard_too_low(benunit, period, parameters)
        )
    person = benunit.members
    deducted = benunit("housing_benefit_non_dep_deductions", period) > 0
    if deducted.any():
        # Reg 74(8)(a), NI reg 72(8)(a): the model can still deduct for
        # an under-25 on assessment-phase income-related ESA.
        assessment = (
            (person("age", period) < 25)
            & (person("esa_income_reported", period) > 0)
            & ~person.benunit("housing_benefit_has_main_phase_esa", period)
        )
        # An ESA report alone defaults to support, without confirming it.
        if stored_as_input(person, "esa_includes_support_component", period):
            assessment = assessment & ~person("esa_includes_support_component", period)
        other_family = person.household.sum(assessment) > person.benunit.sum(assessment)
        shortfall = shortfall | (deducted & benunit.any(other_family))
    # A looked-after young person whom the Leaving Care Act excludes has an
    # ordinary bedroom (is_care_leaver_outside_housing_benefit_family). The
    # extra room doesn't stand in for theirs, so zero means none here, whether
    # or not they are in education that counts for Child Benefit.
    looked_after = person("is_looked_after_child", period) | person(
        "is_placed_for_adoption", period
    )
    has_own_room = benunit.any(
        looked_after & person("is_care_leaver_outside_housing_benefit_family", period)
    )
    return spare | (shortfall & ~has_own_room) | accommodation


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
        "place in specified or temporary accommodation. Income and deductions "
        "alone do not override zero. The model retains the room for a taper "
        "with a potentially missing allowance or disregard, or a deduction "
        "for a possible assessment-phase ESA exemption, except with a looked-after "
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
