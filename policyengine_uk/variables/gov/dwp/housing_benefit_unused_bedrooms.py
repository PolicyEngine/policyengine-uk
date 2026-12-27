from policyengine_uk.model_api import *


def has_spare_bedroom(benunit, period):
    # Only an explicit zero rules out a room. The default (-1) is unknown.
    spare = benunit.household("housing_benefit_unused_bedrooms", period) != 0
    if spare.all():
        return spare
    # The model treats a looked-after 16- or 17-year-old whom the Leaving Care
    # Act excludes from benefits as placed. By HB Regs 2006 reg 19(2)(c) they
    # are not a "young person", so they occupy a bedroom of their own (reg
    # 13D(3)(b)). The extra bedroom stands in for it.
    person = benunit.members
    leaver = benunit.any(
        person("is_child_or_young_person_placed_with_family", period)
        & person("is_excluded_from_benefits_under_leaving_care_act", period)
    )
    # The applicable amount leaves out the children's amounts (#2825), the
    # components for limited capability for work, and the disability premium
    # for a benefit or blindness entered without the disability indicator
    # (#3429). The earnings disregard leaves out a carer's £20 a week. Where
    # income is above the applicable amount, the award may already be too low,
    # and losing the bedroom could take it further from the law.
    benefits = [
        "pip",
        "dla",
        "armed_forces_independence_payment",
        "sda",
        "incapacity_benefit",
    ]
    no_premium = (
        person("is_blind", period) | (add(person, period, benefits) > 0)
    ) & ~person("is_disabled_for_benefits", period)
    understated = benunit.any(
        person("is_child_or_young_person_for_housing_benefit", period)
        | (
            person("is_claimant_or_partner", period)
            & (
                no_premium
                | person("esa_includes_support_component", period)
                | person("has_own_esa_award", period)
                | person("is_entitled_to_carer_benefit", period)
            )
        )
    ) | benunit("housing_benefit_claimant_has_limited_capability_for_work", period)
    # The disregard for specified or temporary accommodation starts in October
    # 2026. Add it back, because the taper can still apply before then.
    income = add(
        benunit,
        period,
        [
            "housing_benefit_applicable_income",
            "housing_benefit_specified_or_temporary_accommodation_disregard",
        ],
    )
    tapered = income > benunit("housing_benefit_applicable_amount", period)
    return spare | leaver | (understated & tapered)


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
        "a spare bedroom. A count of zero leaves the extra bedroom in place "
        "for a placed 16- or 17-year-old whom the Leaving Care Act excludes "
        "from benefits, and where the model may already understate the award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )

    def formula(household, period, parameters):
        return -1
