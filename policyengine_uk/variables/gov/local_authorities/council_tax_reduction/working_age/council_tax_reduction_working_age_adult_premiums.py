from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_adult_premium_conditions,
    working_age_couple,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


class council_tax_reduction_working_age_adult_premiums(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction adult premiums"
    documentation = (
        "Annual disability, severe disability, enhanced disability and carer "
        "premiums in a working-age applicable amount in Scotland or Wales, at "
        "each country's own amounts. Who qualifies follows the model's "
        "legacy-benefit disability premium (disability_premium) and Council "
        "Tax Reduction's own enhanced disability premium condition "
        "(council_tax_reduction_enhanced_disability_premium) and severe "
        "disability premium test (council_tax_reduction_severe_disability_"
        "premium), including whether that premium is at the single or couple "
        "rate; where the household head applies alone, the conditions are her "
        "own, as in council_tax_reduction_premiums. The carer premium is paid "
        "for each qualifying applicant or partner, once where partners care "
        "for the same person. "
        "The disability premium also counts an applicant or partner whose "
        "disability benefit stopped because of a hospital stay, unless the "
        "applicant has limited capability for work "
        "(council_tax_reduction_applicant_has_limited_capability_for_work) or "
        "the family has Universal Credit. A Scottish applicant whose partner "
        "is the patient and has no part in the Universal Credit award still "
        "gets it. Attendance Allowance, Disability Living Allowance and "
        "Personal Independence Payment must have been paid before the stay "
        "stopped them "
        "(disability_benefit_first_awarded_during_hospital_stay). From 2023-24 "
        "Scotland's own payments need not have been. In Wales, Personal "
        "Independence Payment that stopped counts "
        "only where the patient is the applicant. Only a person liable for the "
        "council tax can apply. Where is_council_tax_reduction_applicant does "
        "not name one, the premium is due if it would be with either liable "
        "partner as the applicant. "
        "The hospital inputs cover the care and daily living components, not a "
        "mobility component, lowest rate care component or armed forces "
        "independence payment that stopped. They "
        "do not record the rate, so they add no enhanced disability premium. "
        "Limited capability for work also rules out a disability premium that "
        "rests on a benefit in payment or on blindness "
        "(num_disabled_claimants_or_partners_for_legacy_benefits), but not one "
        "from the generic disability input, Adult Disability Payment or Child "
        "Disability Payment. The model leaves out the employment and support "
        "allowance components."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/12",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/17",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/paragraph/10/2022-03-31",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/10",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7/paragraph/17",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        scotland = is_scotland_scheme(benunit.household("country", period))
        scot = p.scotland.council_tax_reduction.working_age.adult_premiums
        wales = p.wales.council_tax_reduction.working_age.adult_premiums

        def amount(node, field=None):
            s = getattr(scot, node)
            w = getattr(wales, node)
            if field is not None:
                s, w = getattr(s, field), getattr(w, field)
            return where(scotland, s, w)

        couple = working_age_couple(benunit, period)
        disability, enhanced, severe, severe_double = (
            working_age_adult_premium_conditions(benunit, period, parameters)
        )
        weekly = (
            disability
            * where(
                couple,
                amount("disability_premium", "couple"),
                amount("disability_premium", "single"),
            )
            + enhanced
            * where(
                couple,
                amount("enhanced_disability_premium", "couple"),
                amount("enhanced_disability_premium", "single"),
            )
            + severe
            * where(
                severe_double,
                amount("severe_disability_premium", "couple"),
                amount("severe_disability_premium", "single"),
            )
            + benunit("council_tax_reduction_working_age_carers", period)
            * amount("carer_premium")
        )
        return weekly * WEEKS_IN_YEAR
