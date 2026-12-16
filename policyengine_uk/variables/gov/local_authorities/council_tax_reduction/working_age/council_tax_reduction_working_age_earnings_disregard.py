from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._net_earnings import (
    person_net_earnings,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_adult_premium_conditions,
    working_age_applicant_or_partner,
    working_age_child,
    working_age_couple,
    working_age_lone_parent,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_scotland_scheme,
    uses_pre_2022_scottish_ctr,
)


def _exempt_work_disregard(benunit, period, parameters, earnings, partner_limit):
    """Schedule 7 para 12 allows the higher of the applicable work limits."""
    person = benunit.members
    p = parameters(period).gov.dwp.ESA.exempt_work
    limit = where(
        person("esa_income_remunerative_work_hours", period) < p.hours_limit,
        person("esa_exempt_work_higher_earnings_limit", period),
        p.lower_earnings_limit,
    )
    pay = person("esa_exempt_work_earnings", period)
    qualifies = (
        add(person, period, ["esa_contrib", "incapacity_benefit", "sda"]) > 0
    ) | person("receives_limited_capability_for_work_credits", period)
    worker = working_age_applicant_or_partner(person, period) & qualifies
    exempt = worker & (pay > 0) & (pay <= limit)
    # The family earnings cap limits this to the partner's actual earnings.
    worker_pay = benunit.sum(exempt * earnings)
    return min_(benunit.max(exempt * limit), worker_pay + partner_limit)


class council_tax_reduction_working_age_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction earnings disregard"
    documentation = (
        "Annual earnings disregarded in a working-age council tax reduction "
        "claim in Scotland, Wales, Merton, Newham or Kingston upon Thames. "
        "A lone parent gets £25 a week. Other families get £20 where the "
        "applicable amount includes a disability or severe disability "
        "premium. In the three London schemes the ESA support component "
        "also qualifies. In Scotland it also applies to an applicant on Universal "
        "Credit with a limited capability for work or work-related activity "
        "assessment under the rules in force from 20 June 2022. Model year "
        "2022 uses the 30 April rules, which require the applicant's award to "
        "include either capability element. From model year 2023 the applicant "
        "needs a capability assessment and an award of Universal Credit. "
        "The model checks the named applicant, or either liable partner if no "
        "single liable applicant is named. Either member of the "
        "couple can meet each of the age and employment conditions. Otherwise, with a "
        "carer benefit in payment, £20 of the carers' own "
        "earnings, plus up to £10 of a non-carer partner's earnings within the "
        "same £20. In Scotland, where the carer premium is included but no "
        "one in the family has a carer benefit in payment (an award of "
        "Universal Credit with the carer element, or a carer benefit an "
        "overlapping benefit reduces to nil), the £20 is approximated against "
        "the family's earnings, which can exceed the £10 limit on a non-carer "
        "partner's earnings. Otherwise £10 for a couple and £5 for a single "
        "applicant. "
        "Applicants without Universal Credit who meet a work condition have "
        "£17.10 more disregarded if their earnings cover the other disregard, "
        "their childcare charges and the £17.10; for a couple's disability "
        "condition, the disabled member must be the one in remunerative work, "
        "and in Scotland from April 2022 only employed earnings count. "
        "Scotland applies the disregards to Universal Credit earnings too, "
        "without the £17.10. Wales and the London schemes use the Secretary "
        "of State's Universal Credit income figure without further disregards. "
        "The London schemes also allow exempt work and disregard all earnings "
        "on passporting benefits. The model omits supervised work and special "
        "occupations. The disregard cannot exceed net earnings."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/3",
        "https://www.legislation.gov.uk/ssi/2022/161/regulation/3/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/8",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/1995/311/regulation/17",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/39",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        country = benunit.household("country", period)
        scotland = is_scotland_scheme(country)
        scotland_working_age = p.scotland.council_tax_reduction.working_age
        scot = scotland_working_age.earnings_disregard
        wales = p.wales.council_tax_reduction.working_age.earnings_disregard
        merton, newham, kingston = (
            council.council_tax_reduction.working_age.earnings_disregard
            for council in (p.merton, p.newham, p.kingston_upon_thames)
        )
        area = benunit.household("local_authority", period)
        pensioner = benunit("council_tax_reduction_pensioner", period)
        in_merton = is_merton_working_age(area, country, pensioner) & merton.in_effect
        in_newham = is_newham_working_age(area, country, pensioner) & newham.in_effect
        in_kingston = (
            is_kingston_upon_thames_working_age(area, country, pensioner)
            & kingston.in_effect
        )
        london = in_merton | in_newham | in_kingston

        def rate(name):
            return select(
                [scotland, in_merton, in_newham, in_kingston],
                [getattr(scheme, name) for scheme in (scot, merton, newham, kingston)],
                default=getattr(wales, name),
            )

        person = benunit.members
        claimant_or_partner = working_age_applicant_or_partner(person, period)
        share = benunit(
            "council_tax_reduction_pension_contribution_deduction_rate", period
        )
        net_pay = person_net_earnings(person, period, benunit.project(share))
        person_earnings = where(
            benunit.project(london),
            claimant_or_partner * net_pay,
            person("council_tax_reduction_working_age_person_earned_income", period),
        )
        weekly_person_earnings = person_earnings / WEEKS_IN_YEAR
        earnings = where(
            london,
            benunit("council_tax_reduction_net_earnings", period),
            benunit("council_tax_reduction_working_age_earned_income", period),
        )
        weekly_earnings = earnings / WEEKS_IN_YEAR

        lone_parent = working_age_lone_parent(benunit, period)
        couple = working_age_couple(benunit, period)
        has_universal_credit = benunit(
            "council_tax_reduction_working_age_has_universal_credit", period
        )
        # Use the applicant's UC award or assessment. Either member may
        # satisfy the age and employment conditions.
        liable = claimant_or_partner & person(
            "council_tax_reduction_liable_person", period
        )
        named = liable & person("is_council_tax_reduction_applicant", period)
        has_named_applicant = benunit.sum(named) == 1
        uc_applicant = liable & person("is_uc_single_or_joint_claimant", period)
        eligible_uc_applicant = uc_applicant & (
            named | ~benunit.project(has_named_applicant)
        )
        lcwra = person("uc_limited_capability_for_WRA", period)
        applicant_has_assessment = benunit.any(
            eligible_uc_applicant
            & (person("uc_limited_capability_for_work", period) | lcwra)
        )
        applicant_has_award_element = benunit.any(eligible_uc_applicant) & (
            (benunit("uc_LCWRA_element", period) > 0)
            | benunit("council_tax_reduction_working_age_uc_has_lcw_element", period)
        )
        qualifies_through_uc = where(
            uses_pre_2022_scottish_ctr(benunit, period, parameters),
            benunit.any(claimant_or_partner & lcwra),
            (scotland_working_age.uc_lcw_assessment_counts & applicant_has_assessment)
            | (scot.uc_lcw_element_counts & applicant_has_award_element),
        )
        scottish_uc_limited_capability = (
            scotland
            & has_universal_credit
            & qualifies_through_uc
            & benunit.any(claimant_or_partner & ~person("is_SP_age", period))
            & benunit.any(claimant_or_partner & (weekly_person_earnings > 0))
        )
        has_disability_premium, _, has_severe_disability_premium, _ = (
            working_age_adult_premium_conditions(benunit, period, parameters)
        )
        support = (
            benunit.project(london)
            & claimant_or_partner
            & (person("esa_contrib", period) > 0)
            & person("esa_includes_support_component", period)
        )
        disability = (
            has_disability_premium
            | has_severe_disability_premium
            | benunit.any(support)
            | scottish_uc_limited_capability
        )
        # The carer disregard needs a carer benefit in payment (Wales Sch 8
        # para 6: "in receipt of carer's allowance"); in Scotland an award of
        # Universal Credit with the carer element also qualifies.
        carers = benunit("council_tax_reduction_working_age_carers", period)
        # Carer disregard: £20 of the carers' own earnings, plus up to £10 of a
        # non-carer partner's earnings within the £20 (Wales Sch 8 paras 6-7;
        # Scotland Sch 3 paras 6-7). Carers are identified by carer benefit
        # receipt. A Scottish carer premium with no carer benefit in payment
        # in the family (a UC carer element, or a benefit overlapped to nil)
        # falls back to the family's earnings, an approximation.
        is_carer = claimant_or_partner & person("receives_carer_benefit", period)
        carer_earnings = benunit.sum(is_carer * weekly_person_earnings)
        other_earnings = benunit.sum(
            (claimant_or_partner & ~is_carer) * weekly_person_earnings
        )
        named_carers = benunit.sum(is_carer)
        carer_cap = rate("disability_or_carer")
        partner_cap = rate("couple")
        carer_disregard = where(
            named_carers == 0,
            min_(carer_cap, weekly_earnings),
            where(
                couple & (named_carers == 1),
                min_(carer_cap, carer_earnings + min_(partner_cap, other_earnings)),
                min_(carer_cap, carer_earnings),
            ),
        )
        base = select(
            [
                lone_parent,
                disability,
                (named_carers > 0) | (scotland & (carers > 0)),
                couple,
            ],
            [
                min_(rate("lone_parent"), weekly_earnings),
                min_(rate("disability_or_carer"), weekly_earnings),
                carer_disregard,
                min_(rate("couple"), weekly_earnings),
            ],
            min_(rate("single"), weekly_earnings),
        )

        partner_limit = select(
            [in_merton, in_newham, in_kingston],
            [scheme.exempt_work_partner for scheme in (merton, newham, kingston)],
        )
        exempt = _exempt_work_disregard(
            benunit, period, parameters, weekly_person_earnings, partner_limit
        )
        base = where(london, max_(base, exempt), base)
        hours = person("weekly_hours", period)
        age = person("age", period)
        remunerative = hours >= benunit.project(rate("remunerative_work_hours"))
        in_work = benunit.any(claimant_or_partner & remunerative)
        full_time_25_or_over = benunit.any(
            claimant_or_partner
            & (hours >= benunit.project(rate("additional_full_time_hours")))
            & (age >= benunit.project(rate("additional_full_time_age")))
        )
        # For a couple, the member in remunerative work must be the one who
        # meets the disability premium conditions (Wales Sch 8 para
        # 18(2)(b)(v); Scotland Sch 3 para 15(2)(b)(iv)).
        disabled_worker = benunit.any(
            claimant_or_partner
            & person("is_disabled_for_benefits", period)
            & remunerative
        )
        children = benunit.sum(working_age_child(person, period))
        # Schedule 7 para 18(2)(b)(ii). Merton and Kingston require the
        # family premium, nil for new claims under Schedule 3 para 4.
        family = (children > 0) & ~(in_merton | in_kingston)
        work_condition = (
            full_time_25_or_over
            | (couple & family & in_work)
            | (lone_parent & in_work)
            | (has_disability_premium & disabled_worker)
            | benunit.any(support & remunerative)
        )
        childcare = benunit(
            "council_tax_reduction_working_age_childcare_deduction", period
        )
        additional = rate("additional")
        employed_only = scotland & (scot.additional_employed_earnings_only > 0)
        employed = benunit(
            "council_tax_reduction_working_age_employed_earned_income", period
        )
        tested_earnings = where(employed_only, employed, earnings)
        required = (base + additional) * WEEKS_IN_YEAR + childcare
        # Schedule 7 para 18 includes equality. Compare annual sums in pence.
        covers_additional = (tested_earnings > 0) & where(
            london,
            np.round(tested_earnings.astype(float), 2) >= np.round(required, 2),
            tested_earnings >= required,
        )
        additional_applies = work_condition & covers_additional & ~has_universal_credit
        weekly = base + additional * additional_applies
        # Schedule 7 para 14 exempts earnings on the legacy benefits.
        passported = benunit("council_tax_reduction_working_age_passported", period)
        weekly = where(has_universal_credit & ~scotland, 0, weekly)
        devolved = benunit("council_tax_reduction_devolved_working_age", period)
        annual = where(london & passported, earnings, weekly * WEEKS_IN_YEAR)
        return where(london | devolved, min_(earnings, annual), 0)
