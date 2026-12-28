from policyengine_uk.model_api import *
from policyengine_uk.utils.partly_entered_inputs import switched_off
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.housing_benefit.housing_benefit_severe_disability_premium import (
    _premium_counting_lodgers,
    _working_age_hospital_scope,
)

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


def hb_premium_for(benunit, period, parameters, name, total):
    # The rent rules add nothing to a total that was entered, or that a
    # reform switches off.
    hb_name = "housing_benefit_severe_disability_premium"
    premium = benunit(hb_name, period)
    fixed = is_supplied_input(benunit, name, period, total) or switched_off(
        benunit, name, period
    )
    if fixed and not is_supplied_input(benunit, hb_name, period, premium):
        _, premium = _premium_counting_lodgers(benunit, period, parameters)
    return premium


class benefits_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Value of premiums for disability and carer status"
    documentation = (
        "Premiums in the Housing Benefit applicable amount. Where the claim "
        "falls under the pension-age regulations "
        "(housing_benefit_pension_age_regulations_apply), the pension-age "
        "schedule: the severe disability premium and the carer premium. "
        "Housing Benefit replaces the shared severe disability baseline with "
        "housing_benefit_severe_disability_premium, which leaves out "
        "commercial lodgers and resident landlords and applies the Great "
        "Britain pension-age couple hospital rules and the covered GB/NI "
        "working-age couple rules. It also adds "
        "housing_benefit_hospital_disability_premium in a working-age claim. "
        "Otherwise it retains the appropriate "
        "shared schedule. This is the switch the personal allowance uses. Council "
        "Tax Reduction chooses the shared schedules separately with "
        "council_tax_reduction_pensioner, and Income Support uses the "
        "working-age schedule."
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
        shared_working_age = benunit("working_age_benefits_premiums", period)
        shared_sdp = benunit("severe_disability_premium", period)
        hb_sdp = hb_premium_for(
            benunit,
            period,
            parameters,
            "working_age_benefits_premiums",
            shared_working_age,
        )
        # Keep the original total exactly when HB changes no component.
        working_age_hb = where(
            _working_age_hospital_scope(benunit, period, parameters)
            & (hb_sdp != shared_sdp),
            shared_working_age - shared_sdp + hb_sdp,
            shared_working_age,
        ) + benunit("housing_benefit_hospital_disability_premium", period)
        shared_pension_age = benunit("pension_age_benefits_premiums", period)
        pension_age_premiums = (
            shared_pension_age
            - benunit("pension_age_severe_disability_premium", period)
            + hb_premium_for(
                benunit,
                period,
                parameters,
                "pension_age_benefits_premiums",
                shared_pension_age,
            )
        )
        return where(
            benunit("housing_benefit_pension_age_regulations_apply", period),
            pension_age_premiums,
            working_age_hb,
        )
