from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    possible_applicants,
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
        "an Employment and Support Allowance award worked out from entered "
        "facts (esa_contrib_use_assessed_award) with weeks in the support "
        "group. In those weeks the enhanced disability premium applies instead "
        "of the disability premium. On Universal Credit either partner's award "
        "does this. Without it only the applicant's does: a partner's brings "
        "the component alone, and only where no disability premium is due. "
        "Where is_council_tax_reduction_applicant doesn't name one applicant, "
        "the couple is taken to choose the better one. The work-related "
        "activity component is not modelled."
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
        # SSI 2021/249 Sch 1 paras 12(8), 14, 18, 20, 22 and 24.
        scotland = is_scotland_scheme(benunit.household("country", period))
        p = parameters(period).gov
        scheme = p.local_authorities.scotland.council_tax_reduction.working_age
        if scheme.in_effect and scotland.any():
            person = benunit.members
            support, work_related, _ = assessed_award_weeks(person, period)
            if (support > 0).any():
                support = support * working_age_applicant_or_partner(person, period)
                weeks = benunit.max(support)
                disability, enhanced, *_ = working_age_adult_premium_conditions(
                    benunit, period, parameters
                )
                couple = working_age_couple(benunit, period)
                ordinary = scheme.adult_premiums.disability_premium
                extra = scheme.adult_premiums.enhanced_disability_premium
                component = p.dwp.ESA.contrib.support_component
                # Adjust only the support weeks. Keep an existing enhanced
                # premium, and any severe disability or carer premiums.
                weekly_change = (
                    component
                    - disability * where(couple, ordinary.couple, ordinary.single)
                    + ~enhanced * where(couple, extra.couple, extra.single)
                )
                # Either partner can qualify a UC couple for the component.
                with_uc = weeks * weekly_change
                # Without UC the applicant's own support weeks count in the same
                # way (paras 12(8)(a) and 14(1)(a)). Weeks that only the partner
                # has bring neither change, and the component only without the
                # disability premium (para 20(1)). An applicant in the
                # work-related group would get that group's component instead
                # (para 20(2)), which the model doesn't have. Award years end
                # in the support group, so the shorter spell is inside the
                # longer one.
                as_applicant = support * benunit.project(weekly_change) + (
                    (benunit.project(weeks) - support)
                    * benunit.project(~disability)
                    * (work_related == 0)
                    * component
                )
                can_apply = possible_applicants(benunit, period)
                without_uc = where(
                    benunit.any(can_apply),
                    benunit.max(where(can_apply, as_applicant, -np.inf)),
                    0,
                )
                own_amount = own_amount + scotland * where(
                    has_universal_credit, with_uc, without_uc
                )
        return where(
            universal_credit_route,
            benunit("uc_maximum_amount", period),
            own_amount,
        )
