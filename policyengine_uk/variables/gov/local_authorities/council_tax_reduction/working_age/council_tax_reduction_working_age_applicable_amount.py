from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import assessed_award_weeks
from policyengine_uk.utils.single_precision import exact_amount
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


def esa_component_additions(benunit, period, parameters):
    """What awards of Employment and Support Allowance worked out from entered
    facts change in a year's applicable amount, in Scotland and Wales.

    SSI 2021/249 Sch 1 paras 12(8), 14 and 18-24; before April 2022, SSI 2012/303
    Sch 1 paras 10(9), 12 and 18-24; WSI 2013/3029 Sch 7 paras 10(8), 12 and 18-24.
    """
    person = benunit.members
    support, work_related, assessment = (
        weeks * working_age_applicant_or_partner(person, period)
        for weeks in assessed_award_weeks(person, period)
    )
    main_phase = support + work_related
    if not (main_phase + assessment).any():
        return benunit.empty_array()

    p = parameters(period).gov.local_authorities
    scotland = is_scotland_scheme(benunit.household("country", period))
    wales = is_wales_scheme(benunit.household("country", period))
    scottish = p.scotland.council_tax_reduction.working_age
    welsh = p.wales.council_tax_reduction.working_age
    couple = working_age_couple(benunit, period)

    def rate(node, field):
        return where(scotland, scottish[node][field], welsh[node][field])

    def premium(name):
        amounts = scottish.adult_premiums[name], welsh.adult_premiums[name]
        scottish_amount, welsh_amount = (
            where(couple, amount.couple, amount.single) for amount in amounts
        )
        return where(scotland, scottish_amount, welsh_amount)

    has_disability, has_enhanced, *_ = working_age_adult_premium_conditions(
        benunit, period, parameters
    )
    disability = has_disability * premium("disability_premium")
    # Only the support group brings the enhanced premium, and never a second one.
    enhanced = ~has_enhanced * premium("enhanced_disability_premium")
    support_rate = rate("esa_component", "support")
    work_rate = rate("esa_component", "work_related_activity")

    # On Universal Credit in Scotland since 2022-23 (the rule began on 3 November
    # 2022, SSI 2022/271 reg 3(2)) either partner's group
    # counts, and the higher component applies (para 20(3)).
    support_weeks = benunit.max(support)
    main_weeks = benunit.max(main_phase)
    for_either = (
        support_weeks * (support_rate + enhanced)
        + (main_weeks - support_weeks) * work_rate
        - main_weeks * disability
    )

    # Otherwise it depends on who applies. An applicant with an award has limited
    # capability for work, or is treated as having it in the assessment phase (SI
    # 2013/379 reg 26), so gets no disability premium. Their own group's component
    # goes first (para 20(2)). In weeks without one, a partner's component counts
    # unless a disability premium is due (para 20(1)). Award years end in the
    # main phase, so the shorter spell in it is inside the longer one.
    project = benunit.project
    component = where(
        support > 0, project(support_rate), (work_related > 0) * project(work_rate)
    )
    partner_component = project(benunit.sum(component)) - component
    partner_weeks = max_(project(benunit.sum(main_phase)) - 2 * main_phase, 0)
    as_applicant = (
        main_phase * component
        + support * project(enhanced)
        - (main_phase + assessment) * project(disability)
        + partner_weeks
        * partner_component
        * (project(~has_disability) | (assessment > 0))
    )
    can_apply = possible_applicants(benunit, period)
    for_applicant = where(
        benunit.any(can_apply),
        benunit.max(where(can_apply, as_applicant, -np.inf)),
        0,
    )
    either_counts = (
        scotland
        & bool(scottish.in_effect)
        & benunit("council_tax_reduction_working_age_has_universal_credit", period)
    )
    return (scotland | wales) * where(either_counts, for_either, for_applicant)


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
        "country's own amounts. An Employment and Support Allowance award worked "
        "out from entered facts (esa_contrib_use_assessed_award) adds one "
        "component for its weeks in the support or work-related activity group. "
        "An applicant with such an award gets no disability premium, in the "
        "assessment phase either, and one in the support group gets the enhanced "
        "disability premium. A partner's award brings the component alone, and "
        "only where no disability premium is due and the applicant has no "
        "component. For a Scottish family on Universal Credit since 2022-23, "
        "either partner's group counts as the applicant's does, and the higher "
        "component applies. Where is_council_tax_reduction_applicant doesn't "
        "name one applicant, the couple is taken to choose the better one."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/35",
        "https://www.legislation.gov.uk/ssi/2012/303/schedule/1/2021-04-01",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/3",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7",
    )

    def formula(benunit, period, parameters):
        wales = is_wales_scheme(benunit.household("country", period))
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        universal_credit_route = wales & has_universal_credit
        # Recover the pennies before summing. Adding stored floats first can
        # move a half-penny award below the payment threshold.
        own_amount = sum(
            exact_amount(benunit(name, period))
            for name in (
                "council_tax_reduction_working_age_personal_allowance",
                "council_tax_reduction_working_age_child_amounts",
                "council_tax_reduction_working_age_adult_premiums",
            )
        )
        own_amount = own_amount + esa_component_additions(benunit, period, parameters)
        return where(
            universal_credit_route,
            benunit("uc_maximum_amount", period),
            own_amount,
        )
