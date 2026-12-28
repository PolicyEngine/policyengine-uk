from typing import NamedTuple
from datetime import date

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age.council_tax_reduction_esa_component import (
    selected_esa_component,
)
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    meets_legacy_disability_premium_condition,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    applicant_family,
    award_includes_limited_capability,
    sole_claimant_has_limited_capability_element,
    has_trading_loss,
    working_age_adult_premium_conditions,
    working_age_applicant_or_partner,
    working_age_child,
    working_age_couple,
    working_age_lone_parent,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._earnings import (
    london_disregard_schemes,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham,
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
    qualifies = (
        add(person, period, ["esa_contrib", "incapacity_benefit", "sda"]) > 0
    ) | person("receives_limited_capability_for_work_credits", period)
    worker = working_age_applicant_or_partner(person, period) & qualifies
    # ESA regulation 45 tests the worker's own weekly net earnings.
    exempt = worker & (earnings > 0) & (earnings <= limit)
    # The family earnings cap limits this to the partner's actual earnings.
    worker_pay = benunit.sum(exempt * earnings)
    return min_(benunit.max(exempt * limit), worker_pay + partner_limit)


def _main_phase_esa(benunit, period, london):
    """Applicants and partners with an ESA component in a London scheme.

    Schedule 3 paras 18 to 22. A limited capability decision identifies the
    work-related activity group when there is no support component.
    """
    person = benunit.members
    assessed = person("uc_limited_capability_for_work", period) | person(
        "uc_limited_capability_for_WRA", period
    )
    return (
        benunit.project(london)
        & working_age_applicant_or_partner(person, period)
        & (person("esa_contrib", period) > 0)
        & (person("esa_includes_support_component", period) | assessed)
    )


def _disability_payment_suspended_in_hospital(person, period):
    """Hospital suspensions under Merton and Kingston para 58 and Newham 58B."""
    return person(
        "would_receive_aa_or_dla_care_but_for_hospital_stay", period
    ) | person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
        period,
    )


def _london_childcare_last_age(benunit, period, london_rate):
    """The age in paragraph 58(6) or Newham 58B(6). Care counts until the first
    Monday in September after the birthday on which a child reaches it."""
    # Merton 58(13), Newham 58B(14) and Kingston 58(14) specify DLA care
    # and PIP daily living. Kingston lists Child Disability Payment in
    # 58(6)(aa). Only Newham includes Armed Forces Independence Payment.
    person = benunit.members
    newham = is_newham(person.household("local_authority", period))
    disabled = (
        (person("attendance_allowance", period) > 0)
        | (person("dla_sc", period) > 0)
        | (person("pip_dl", period) > 0)
        | (person("child_disability_payment", period) > 0)
        | (person("adult_disability_payment", period) > 0)
        | (newham & (person("armed_forces_independence_payment", period) > 0))
        | person("is_blind", period)
        | _disability_payment_suspended_in_hospital(person, period)
    )
    return where(
        disabled,
        benunit.project(london_rate("disabled_childcare_last_age")),
        benunit.project(london_rate("childcare_last_age")),
    )


def _london_eligible_childcare(benunit, period, london_rate, for_income):
    """Each person's eligible charges for the year, the children they are for,
    and whether the family has a child in respect of whom they can be paid.

    An entry of council_tax_reduction_eligible_childcare_expenses settles both
    uses. Without one, the income calculation counts only children who stay
    below the limit all year. A child who has reached that age may be past the
    September cut-off, so counting their care could give a reduction the scheme
    refuses. The £17.10 test then counts every child up to the age.
    """
    person = benunit.members
    child = working_age_child(person, period)
    adults = working_age_applicant_or_partner(person, period)
    entered = person("council_tax_reduction_eligible_childcare_expenses", period)
    given = (entered >= 0) & ~benunit.project(has_trading_loss(benunit, period))
    spent = max_(0, person("childcare_expenses", period))
    age = person("age", period)
    last_age = _london_childcare_last_age(benunit, period, london_rate)
    if for_income:
        within = child & (np.floor(age) < last_age)
        # The only September in this tax year. If the qualifying birthday
        # falls on or after its first Monday, the following one is next year.
        # Ignore dates inferred from age, and zeros for other family members.
        if period in person.get_holder("date_of_birth").get_input_periods(
            person.simulation.branch_name
        ):
            september = date(period.start.year, 9, 1)
            monday = period.start.year * 10_000 + 901 + (-september.weekday()) % 7
            born = np.asarray(person("date_of_birth", period), dtype=np.int64)
            birthday = born + np.asarray(last_age, dtype=np.int64) * 10_000
            within = within | (child & (born > 0) & (birthday >= monday))
        # A parent's record could be for the care of an older child, also where
        # that child's own entry is nil.
        parent_entry_counts = adults & ~benunit.project(benunit.any(child & ~within))
    else:
        within = child & (age <= last_age)
        parent_entry_counts = adults
    charged_child = child & (given | within)
    charges = where(
        given,
        min_(entered, spent) * (child | adults),
        spent * (within | parent_entry_counts),
    )
    has_child = benunit.any(charged_child) | (
        benunit.any(adults & given & (charges > 0)) & benunit.any(child)
    )
    return charges, charged_child, has_child


def _london_childcare_charges(
    benunit,
    period,
    remunerative,
    esa_member,
    premium_member,
    london_rate,
    for_income,
):
    """Charges in paras 57(1)(c) and 58, and in Schedule 7 para 18(3)(b), up
    to the weekly maximum and before the limit to earnings.

    In the Schedule 7 test, if earnings cannot cover the full capped charges,
    the charges already use up the earnings left after the ordinary disregard.
    The applicant cannot also cover £17.10, even where tax credits meet the
    shortfall.
    """
    person = benunit.members
    adults = working_age_applicant_or_partner(person, period)
    # Merton para 58(10), Kingston para 58(11), Newham para 58B(11).
    # Attribute the incapacity to the partner who is not working.
    incapacity_benefits = [
        "attendance_allowance",
        "incapacity_benefit",
        "sda",
        "dla",
        "pip",
        "armed_forces_independence_payment",
        "adult_disability_payment",
    ]
    incapacitated = (
        esa_member
        | premium_member
        | (add(person, period, incapacity_benefits) > 0)
        | _disability_payment_suspended_in_hospital(person, period)
        | (
            person("limited_capability_for_work_for_196_days", period)
            & ~benunit.project(has_trading_loss(benunit, period))
        )
    )
    qualifies = benunit.any(adults & remunerative) & ~benunit.any(
        adults & ~remunerative & ~incapacitated
    )
    charges, child, has_child = _london_eligible_childcare(
        benunit, period, london_rate, for_income
    )
    # Paragraph 57(3) counts children with paid care. Charges recorded
    # on a parent alone use the single-child cap.
    cap = where(
        benunit.sum(child & (charges > 0)) >= 2,
        london_rate("childcare_two_or_more_children"),
        london_rate("childcare_one_child"),
    )
    return where(
        qualifies & has_child,
        min_(benunit.sum(charges), cap * WEEKS_IN_YEAR),
        0,
    )


def london_childcare_charges(benunit, period, parameters, for_income):
    """Yearly childcare charges that Merton, Newham and Kingston allow a
    working-age applicant, or nil in every other scheme. ``for_income`` picks
    the ones to take off income, and not those for the £17.10 test
    (_london_eligible_childcare)."""
    areas, schemes = london_disregard_schemes(benunit, period, parameters)
    london = np.logical_or.reduce(areas)
    if not london.any():
        return benunit.empty_array()

    def london_rate(name):
        return select(areas, [getattr(scheme, name) for scheme in schemes])

    person = benunit.members
    has_disability_premium, _, _, _ = working_age_adult_premium_conditions(
        benunit, period, parameters
    )
    charges = _london_childcare_charges(
        benunit,
        period,
        person("weekly_hours", period)
        >= benunit.project(london_rate("remunerative_work_hours")),
        _main_phase_esa(benunit, period, london),
        benunit.project(has_disability_premium)
        & meets_legacy_disability_premium_condition(person, period),
        london_rate,
        for_income,
    )
    return where(london, charges, 0)


class council_tax_reduction_working_age_earnings_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction earnings disregard"
    documentation = (
        "Annual earnings disregarded in a working-age council tax reduction "
        "claim in Scotland and Wales, in Newham from 2023–24, and in Merton "
        "and Kingston upon Thames from 2025–26. It is zero for pensioners "
        "and for working-age applicants outside these schemes, including "
        "those in all other English councils. "
        "A lone parent gets £25 a week. Other families get £20 where the "
        "applicable amount includes a disability or severe disability "
        "premium. In the three London schemes either the ESA work-related "
        "activity component or the support component also qualifies. See "
        "council_tax_reduction_esa_component for past claims and credits. "
        "A partner with only National Insurance credits for limited capability "
        "for work counts as incapacitated for the childcare charges only if "
        "limited_capability_for_work_for_196_days is set (Merton paragraph "
        "58(10)(g), Newham 58B(11)(g) and Kingston 58(11)(g)). "
        "In Scotland the £20 also applies to an applicant on Universal "
        "Credit with a limited capability for work or work-related activity "
        "assessment under the rules in force from 20 June 2022. Model year "
        "2022 uses the 30 April rules, which require the applicant's award to "
        "include either capability element. From model year 2023 the applicant "
        "needs a capability assessment and an award of Universal Credit. "
        "The model checks the named applicant, or either liable partner if no "
        "single liable applicant is named. Either member of the "
        "couple can meet each of the age and employment conditions. "
        "Otherwise carers with a benefit in payment get up to £20 of their "
        "own earnings disregarded. Up to £10 of a non-carer partner's "
        "earnings can count towards the same £20. In Scotland a family can "
        "get the carer premium through the Universal Credit carer element "
        "or when an overlapping benefit reduces a carer benefit to nil. "
        "If nobody receives a carer benefit the model applies the £20 to "
        "family earnings, which can exceed the £10 limit on a non-carer "
        "partner's earnings. Other couples get £10 and single applicants £5. "
        "Applicants without Universal Credit who meet a work condition have "
        "£17.10 more disregarded if their earnings cover the other disregard, "
        "their qualifying childcare charges and the £17.10. In a couple "
        "the worker must meet the disability or ESA condition to qualify "
        "through that route. In Scotland from April 2022 only employed "
        "earnings count. The London schemes count eligible childcare when "
        "a working parent's partner is incapacitated. Merton paragraph "
        "58(10)(h), Newham 58B(11)(h) and Kingston 58(11)(h) include long-term "
        "and higher-rate short-term incapacity benefit. The model records "
        "one amount, so it also counts the excluded lower short-term rate. "
        "The model assumes qualifying care. For the September cut-offs it "
        "uses council_tax_reduction_eligible_childcare_expenses where that is "
        "entered, and otherwise counts every charge for a child of up to 15, "
        "or 16 if disabled, in the £17.10 test. "
        "The London schemes extend the age limit for blindness or a listed "
        "disability benefit, including DLA care and PIP daily living. "
        "It does not track work before leave, custody or hospital stays "
        "apart from reported benefit suspensions. "
        "An award of Working Tax Credit with the 30-hour element also "
        "meets the London work condition while tax credits are in force. "
        "In Newham a couple with a child meet the work condition if one of "
        "them works 16 hours. In Merton having a child is enough only where "
        "the claim keeps the family premium "
        "(council_tax_reduction_family_premium_protected, Schedule 3 "
        "paragraph 4A), and in Kingston upon Thames it never is, because "
        "the ordinary premium has ended. The other routes, such as a disabled "
        "worker, an ESA component or 30 hours at 25 or over, do not need the "
        "premium. "
        "The model does not track the eight weeks after a carer benefit ends. "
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
        "https://www.newham.gov.uk/downloads/file/5876/council-tax-reduction-scheme-2023",
        "https://www.legislation.gov.uk/uksi/2002/2005/regulation/20/2023-04-02",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.kingston.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%202026%20-%202027.pdf",
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/45",
        "https://www.legislation.gov.uk/uksi/1995/311/regulation/17",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/39",
    )

    def formula(benunit, period, parameters):
        return _Disregards.calculate(benunit, period, parameters).earnings


class _Disregards(NamedTuple):
    """The additional amount can come from earnings or WTC, never both."""

    earnings: np.ndarray
    working_tax_credit: np.ndarray

    @classmethod
    def calculate(cls, benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        country = benunit.household("country", period)
        scotland = is_scotland_scheme(country)
        scotland_working_age = p.scotland.council_tax_reduction.working_age
        scot = scotland_working_age.earnings_disregard
        wales = p.wales.council_tax_reduction.working_age.earnings_disregard
        areas, schemes = london_disregard_schemes(benunit, period, parameters)
        in_merton, _, in_kingston = areas
        london = np.logical_or.reduce(areas)

        def london_rate(name):
            return select(areas, [getattr(scheme, name) for scheme in schemes])

        def rate(name):
            return where(
                london,
                london_rate(name),
                where(scotland, getattr(scot, name), getattr(wales, name)),
            )

        person = benunit.members
        claimant_or_partner = working_age_applicant_or_partner(person, period)
        weekly_person_earnings = (
            person("council_tax_reduction_working_age_person_earned_income", period)
            / WEEKS_IN_YEAR
        )
        earnings = benunit("council_tax_reduction_working_age_earned_income", period)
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
        assessed = person("uc_limited_capability_for_work", period) | lcwra
        # A sole claimant whose award includes the element has been assessed.
        applicant_has_assessment = benunit.any(eligible_uc_applicant & assessed) | (
            benunit.any(eligible_uc_applicant)
            & sole_claimant_has_limited_capability_element(benunit, period)
        )
        applicant_has_award_element = benunit.any(eligible_uc_applicant) & (
            award_includes_limited_capability(benunit, period)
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
        esa_component = person("council_tax_reduction_esa_component", period) > 0
        disability = (
            has_disability_premium
            | has_severe_disability_premium
            | benunit.any(esa_component)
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

        exempt = _exempt_work_disregard(
            benunit,
            period,
            parameters,
            weekly_person_earnings,
            london_rate("exempt_work_partner"),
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
        # For couples the working member must qualify for the premium
        # (London Sch 7 para 18(2)(b)(iv) and Sch 3 para 10, Wales Sch 8
        # para 18(2)(b)(v), Scotland Sch 3 para 15(2)(b)(iv)).
        disabled = where(
            benunit.project(london),
            meets_legacy_disability_premium_condition(person, period),
            person("is_disabled_for_benefits", period),
        )
        disabled_worker = benunit.any(claimant_or_partner & disabled & remunerative)
        children = benunit.sum(working_age_child(person, period))
        # Schedule 7 para 18(2)(b)(ii). Merton and Kingston require the
        # family premium, nil for new claims under Schedule 3 para 4. Merton
        # keeps it on a claim that para 4A protects.
        protected = (
            in_merton
            & ~has_trading_loss(benunit, period)
            & benunit("council_tax_reduction_family_premium_protected", period)
        )
        family = (children > 0) & (~(in_merton | in_kingston) | protected)
        # Paragraph 18(2)(a) requires an actual award with the element.
        devolved = benunit("council_tax_reduction_devolved_working_age", period)
        current_scheme = devolved & where(
            scotland,
            scotland_working_age.in_effect,
            p.wales.council_tax_reduction.working_age.in_effect,
        )
        wtc_worker = (
            (london | (current_scheme & ~has_universal_credit))
            & parameters(period).gov.dwp.tax_credits.active
            & applicant_family(benunit, period)
            & (benunit("working_tax_credit", period) > 0)
            & (benunit("WTC_worker_element", period) > 0)
        )
        # Paragraph 18(2)(b)(iv)(bb) identifies the worker only for a couple.
        disability_work = (
            has_disability_premium | (london & benunit.any(esa_component))
        ) & (disabled_worker | (london & ~couple & in_work))
        work_condition = (
            wtc_worker
            | full_time_25_or_over
            | (couple & family & in_work)
            | (lone_parent & in_work)
            | disability_work
            | benunit.any(esa_component & remunerative)
        )
        # Paragraph 58(10) looks at the partner's incapacity even if the
        # applicant's premium or component takes priority in Schedule 3.
        main_phase_esa = (
            benunit.project(london)
            & claimant_or_partner
            & (person("esa_contrib", period) > 0)
            & (person("esa_includes_support_component", period) | assessed)
        )
        childcare = where(
            london,
            london_childcare_charges(benunit, period, parameters, for_income=False),
            benunit("council_tax_reduction_working_age_childcare_deduction", period),
        )
        additional = rate("additional")
        employed_only = scotland & (scot.additional_employed_earnings_only > 0)
        employed = benunit(
            "council_tax_reduction_working_age_employed_earned_income", period
        )
        tested_earnings = where(employed_only, employed, earnings)
        required = (base + additional) * WEEKS_IN_YEAR + childcare
        # Earnings equal to the sum cover it. Compare annual sums in pence.
        covers_additional = (tested_earnings > 0) & (
            np.round(tested_earnings.astype(float), 2) >= np.round(required, 2)
        )
        additional_applies = work_condition & covers_additional & ~has_universal_credit
        weekly = base + additional * additional_applies
        # Schedule 7 para 14 exempts earnings on the legacy benefits.
        passported = benunit("council_tax_reduction_working_age_passported", period)
        weekly = where(has_universal_credit & ~scotland, 0, weekly)
        annual = where(london & passported, earnings, weekly * WEEKS_IN_YEAR)
        # SSI 2021/249 reg 57(5) and WSI 2013/3029 Sch 9 para 58
        # exclude the earnings case even if the credit is smaller.
        credit = where(
            current_scheme
            & work_condition
            & ~covers_additional
            & ~has_universal_credit,
            min_(
                max_(0, benunit("working_tax_credit", period)),
                additional * WEEKS_IN_YEAR,
            ),
            0,
        )
        return cls(where(london | devolved, min_(earnings, annual), 0), credit)


def working_age_counted_tax_credits(benunit, period, parameters):
    """Share the net amount between unearned income and Welsh childcare."""
    credits = applicant_family(benunit, period) * add(
        benunit, period, ["working_tax_credit", "child_tax_credit"]
    )
    if not parameters(period).gov.dwp.tax_credits.active or not np.any(
        benunit("working_tax_credit", period) > 0
    ):
        return credits
    disregard = _Disregards.calculate(benunit, period, parameters).working_tax_credit
    return credits - applicant_family(benunit, period) * disregard
