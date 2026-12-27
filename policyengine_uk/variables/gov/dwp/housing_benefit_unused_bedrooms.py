from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_pence, exact_weekly_pence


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
    # Zero takes the room away only where the model pays the whole rent limit.
    # Once income or a non-dependant reduces the award, an allowance, disregard
    # or exemption that the model leaves out may have made it too low already,
    # and losing the room could take it further from the law.
    # The disregard for specified or temporary accommodation starts in October
    # 2026. Add it back, because the taper can still apply before then.
    income = exact_pence(
        benunit("housing_benefit_applicable_income", period)
    ) + exact_pence(
        benunit(
            "housing_benefit_specified_or_temporary_accommodation_disregard", period
        )
    )
    applicable_amount = exact_weekly_pence(
        benunit("housing_benefit_applicable_amount", period)
    )
    reduced = (income > applicable_amount) | (
        benunit("housing_benefit_non_dep_deductions", period) > 0
    )
    return spare | leaver | reduced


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
        "from benefits, and wherever income above the applicable amount or a "
        "non-dependant deduction reduces the award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/2",
    )

    def formula(household, period, parameters):
        return -1
