from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import replaces_definition

WORKING_AGE_PREMIUMS = [
    "disability_premium",
    "enhanced_disability_premium",
    "severe_disability_premium",
    "carer_premium",
]

# The pension-age schedules (HB(SPC) Regs 2006 Sch 3 Part 3; CTR (Prescribed
# Requirements) (England) Regs 2012 Sch 2 Part 3; the Scottish and Welsh
# pension-age CTR schedules) have only the severe disability, enhanced
# disability (children only), disabled child and carer premiums. This list
# holds the two adult premiums. The model computes the two child premiums
# separately: housing_benefit_child_disability_premiums for Housing Benefit,
# and council_tax_reduction_pensioner_child_disability_premiums for Council
# Tax Reduction, which council_tax_reduction_premiums adds for a pensioner.
PENSION_AGE_PREMIUMS = [
    "pension_age_severe_disability_premium",
    "carer_premium",
]


class working_age_benefits_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Premiums in the working-age schedules"
    documentation = (
        "The disability, enhanced disability, severe disability and carer "
        "premiums, as in the working-age Housing Benefit and Council Tax "
        "Reduction schedules and the Income Support schedule."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2",
    )
    adds = WORKING_AGE_PREMIUMS


class pension_age_benefits_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Premiums in the pension-age schedules"
    documentation = (
        "The severe disability and carer premiums, as in the pension-age "
        "Housing Benefit and Council Tax Reduction schedules, which have no "
        "adult disability or enhanced disability premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2",
        "https://www.legislation.gov.uk/ssi/2012/319/schedule/1",
        "https://www.legislation.gov.uk/wsi/2013/3035/schedule/2",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4",
    )
    adds = PENSION_AGE_PREMIUMS


class benefits_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Value of premiums for disability and carer status"
    documentation = (
        "Premiums in the Housing Benefit applicable amount. Where the claim "
        "falls under the pension-age regulations "
        "(housing_benefit_pension_age_regulations_apply), the pension-age "
        "schedule: the severe disability premium and the carer premium. "
        "Otherwise the working-age schedule. Both use the Housing Benefit "
        "severe disability premium, with its own residence test. An "
        "explicitly supplied or replaced schedule total takes precedence."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/4",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/4",
    )

    def formula(benunit, period, parameters):
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        # Keep the rest of the schedule and substitute Housing Benefit's
        # severe disability premium for the shared legacy amount.
        premiums = where(
            pension_age,
            benunit("pension_age_benefits_premiums", period),
            benunit("working_age_benefits_premiums", period),
        )
        legacy_severe_premium = where(
            pension_age,
            benunit("pension_age_severe_disability_premium", period),
            benunit("severe_disability_premium", period),
        )
        replace_working_age = not replaces_definition(
            benunit, working_age_benefits_premiums, period
        )
        replace_pension_age = not replaces_definition(
            benunit, pension_age_benefits_premiums, period
        )
        return where(
            where(pension_age, replace_pension_age, replace_working_age),
            premiums
            - legacy_severe_premium
            + benunit("housing_benefit_severe_disability_premium", period),
            premiums,
        )
