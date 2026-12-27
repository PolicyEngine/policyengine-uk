from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_adult_premium_conditions,
    working_age_applicant_or_partner,
    working_age_couple,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
    is_wales_scheme,
)


class council_tax_reduction_working_age_applicable_amount(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction applicable amount"
    documentation = (
        "Annual applicable amount of a working-age applicant in Scotland or "
        "Wales. In Wales, an applicant with an award of Universal Credit uses "
        "the Universal Credit maximum amount, including the housing costs "
        "element (WSI 2013/3029 Sch 6 para 3; monthly amounts times 12/52 "
        "give the same annual total). Otherwise, and for every Scottish "
        "applicant including those on Universal Credit, it is the personal "
        "allowance, the amounts for children, and the adult disability, "
        "severe disability, enhanced disability and carer premiums at each "
        "country's own amounts. Scotland includes one support component for "
        "a calculated support award on Universal Credit. During support weeks "
        "the enhanced disability premium applies instead of the disability premium."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/35",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/3",
    )

    def formula(benunit, period, parameters):
        wales = is_wales_scheme(benunit.household("country", period))
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        universal_credit_route = wales & has_universal_credit
        own_amount = add(
            benunit,
            period,
            [
                "council_tax_reduction_working_age_personal_allowance",
                "council_tax_reduction_working_age_child_amounts",
                "council_tax_reduction_working_age_adult_premiums",
            ],
        )
        # SSI 2021/249 Sch 1 paras 12(8), 14, 18, 20, 22 and 24. Either
        # partner can qualify a UC couple for one support component.
        scotland = is_scotland_scheme(benunit.household("country", period))
        if (scotland & has_universal_credit).any() and parameters(
            period
        ).gov.local_authorities.scotland.council_tax_reduction.working_age.in_effect:
            person = benunit.members
            support, _, _ = assessed_award_weeks(person, period)
            if (support > 0).any():
                weeks = benunit.max(
                    support * working_age_applicant_or_partner(person, period)
                )
                disability, enhanced, *_ = working_age_adult_premium_conditions(
                    benunit, period, parameters
                )
                couple = working_age_couple(benunit, period)
                p = parameters(period).gov
                premiums = p.local_authorities.scotland.council_tax_reduction.working_age.adult_premiums
                ordinary = premiums.disability_premium
                extra = premiums.enhanced_disability_premium
                # Adjust only the support weeks. Keep an existing enhanced
                # premium, and any severe disability or carer premiums.
                weekly_change = (
                    p.dwp.ESA.contrib.support_component
                    - disability * where(couple, ordinary.couple, ordinary.single)
                    + ~enhanced * where(couple, extra.couple, extra.single)
                )
                own_amount = own_amount + (
                    (scotland & has_universal_credit) * weeks * weekly_change
                )
        return where(
            universal_credit_route,
            benunit("uc_maximum_amount", period),
            own_amount,
        )
