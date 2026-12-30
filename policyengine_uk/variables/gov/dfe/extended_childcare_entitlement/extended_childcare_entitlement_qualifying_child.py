from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import foster_income_pence
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.variables.gov.dfe.extended_childcare_entitlement.extended_childcare_entitlement_term_share import (
    foster_term_fraction,
)


class extended_childcare_entitlement_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "qualifying child of working parents for the extended childcare entitlement"
    documentation = (
        "A young child for whom working parents can take up the extended "
        "childcare entitlement in at least one of the year's terms: under "
        "compulsory school age and in England (Childcare Act 2016 "
        "s.1(2)(a)-(b)), not looked after by a local authority unless placed "
        "with a foster parent whose outside work it has agreed, and old "
        "enough by the start of a term (SI 2022/1134 regs 13(2) and 27; SI "
        "2016/1257 regs 3(1) and 35 before 1 December 2022; see "
        "extended_childcare_entitlement_term_share), and not yet at school "
        "for all of them: a reception place meets the entitlement "
        "(early_years_term_share_before_school). A child whose birth or "
        "adoption caused a parent's leave (is_child_parental_leave_is_for) "
        "does not qualify while that parent has only the leave to rely on (SI "
        "2022/1134 reg 16(3)(b)). Confirmed foster parents need no minimum "
        "income, so they do not rely on leave."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2016/5/section/1",
        "https://www.legislation.gov.uk/uksi/2016/1257/regulation/4A/2018-09-01",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/8",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/9",
        "https://www.legislation.gov.uk/uksi/2018/794/made",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/13",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/14",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/15",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/17",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/27",
        "https://www.gov.uk/government/publications/early-education-and-childcare--2/early-education-and-childcare-valid-from-1-april-2026",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe
        age = person("age", period)

        # Compulsory school age starts at the lowest age in the scale
        # (Education Act 1996 s.8); a young child has not reached it.
        compulsory_school_age = p.compulsory_school_age
        compulsory_school_age_start = min(
            threshold
            for threshold, is_compulsory in zip(
                compulsory_school_age.thresholds, compulsory_school_age.amounts
            )
            if is_compulsory
        )
        under_compulsory_school_age = age < compulsory_school_age_start

        country = person.household("country", period)
        in_england = country == country.possible_values.ENGLAND

        # Old enough for at least one term: a child reaching the minimum age
        # after the middle of the year can qualify from the spring term.
        meets_minimum_age = (
            person("extended_childcare_entitlement_term_share", period) > 0
        )
        not_looked_after = ~person("is_looked_after_by_local_authority", period)

        # A child in a state-funded or council-funded reception class is
        # still under compulsory school age, but the school place meets the
        # duty: DfE's statutory guidance (April 2026, footnotes 7 and 17,
        # paras A4.8 and C.6) gives no free hours outside it. Childcare Act
        # 2016 s.1(6) splits a child's hours between this entitlement and the
        # universal one, so both stop when it starts school.
        before_school = person("early_years_term_share_before_school", period)

        # SI 2022/1134 reg 16(3)(b): the leave a child's own birth or adoption
        # caused waives nothing for that child. It matters only for a parent
        # with no other way to meet the conditions.
        # Carer's leave is not for a child, so it waives the minimum for all.
        claimant_or_partner = person("is_claimant_or_partner", period)
        on_carers_leave = (
            person("tax_free_childcare_on_carers_leave", period)
            & parameters(period).gov.hmrc.tax_free_childcare.carers_leave_qualifies
        )
        works_without_parental_leave = claimant_or_partner & (
            on_carers_leave
            | person("tax_free_childcare_self_employment_start_up_period", period)
            | (
                person("in_work", period)
                & person("extended_childcare_entitlement_meets_minimum_income", period)
            )
        )
        meets_without_parental_leave = works_without_parental_leave & (
            (
                person("adjusted_net_income", period)
                <= p.extended_childcare_entitlement.income.limit
            )
            | person(
                "extended_childcare_entitlement_critical_worker_income_exception",
                period,
            )
        )
        partner_meets_without_parental_leave = (
            person.benunit.sum(meets_without_parental_leave)
            - meets_without_parental_leave
        ) > 0
        # Reg 14(4)/15(4): only beside a partner who meets the conditions.
        qualifies_through_partner = (
            person(
                "extended_childcare_entitlement_limited_capability_or_specified_benefit",
                period,
            )
            & partner_meets_without_parental_leave
        )
        relies_on_leave = (
            claimant_or_partner
            & person("tax_free_childcare_qualifying_temporary_absence", period)
            & ~meets_without_parental_leave
            & ~qualifies_through_partner
        )
        leave_waives_nothing = person(
            "is_child_parental_leave_is_for", period
        ) & person.benunit.any(relies_on_leave)

        placement_qualifies = not_looked_after
        foster_parent = confirmed_foster_parent(person, period)
        if np.any(foster_parent):
            in_foster_family = person.benunit.any(foster_parent)
            foster_family_qualifies = foster_family_meets_conditions(
                person,
                period,
                parameters,
                foster_parent,
                on_carers_leave,
                works_without_parental_leave,
            )
            # SI 2022/1134 reg 16(3)(a)(i) has waived the minimum for the
            # person since 30 March 2023, so own children gain from it in
            # every term from April 2023. Before, SI 2016/1257 reg 4A covered
            # the foster child only.
            if period.start.year >= 2023:
                own_child_qualifies = foster_family_qualifies
            else:
                own_child_qualifies = ~leave_waives_nothing & ~person.benunit.any(
                    claimant_or_partner
                    & ~person("extended_childcare_entitlement_work_condition", period)
                )
            foster_child_qualifies = (
                foster_family_qualifies
                & person("foster_child_work_agreed_for_free_hours", period)
                & (foster_term_fraction(person, period, parameters) > 0)
            )
            placement_qualifies = where(
                in_foster_family,
                where(not_looked_after, own_child_qualifies, foster_child_qualifies),
                not_looked_after,
            )
            # Both of these results already allow for a parent's leave.
            leave_waives_nothing = leave_waives_nothing & ~in_foster_family

        return (
            under_compulsory_school_age
            & in_england
            & meets_minimum_age
            & placement_qualifies
            & (before_school > 0)
            & ~leave_waives_nothing
        )


def confirmed_foster_parent(person, period):
    """Claimants and partners whose outside work the council has agreed.

    A foster parent has a child placed with them (SI 2022/1134 reg 8), so the
    input counts only with a looked-after child in the family.
    """
    return (
        person("is_claimant_or_partner", period)
        & person("is_foster_parent", period)
        & person.benunit.any(
            person("is_looked_after_child", period)
            & person("foster_child_work_agreed_for_free_hours", period)
        )
    )


def foster_family_meets_conditions(
    person,
    period,
    parameters,
    foster_parent,
    on_carers_leave,
    meets_without_parental_leave,
):
    """Whether every claimant and partner meets the conditions for each child,
    with no minimum income for confirmed foster parents."""
    p = parameters(period).gov.dfe.extended_childcare_entitlement
    adult = person("is_claimant_or_partner", period)
    limit = whole_pence(p.income.limit)
    lowest_income, highest_income = foster_income_pence(person, period, parameters)
    # SI 2020/712 reg 5 extends the same exception to reg 4A(10A).
    within_limit = (highest_income <= limit) | person(
        "extended_childcare_entitlement_critical_worker_income_exception", period
    )
    # Where the stored amounts leave open which side of the limit the income
    # is, an own child keeps the test of every other working parent.
    own_child = ~person("is_looked_after_child", period)
    own_within_limit = np.where(
        (lowest_income <= limit) & (limit < highest_income),
        person("adjusted_net_income", period) <= p.income.limit,
        within_limit,
    )
    current = person("foster_parent_work_agreed_for_free_hours", period)
    on_parental_leave = person(
        "tax_free_childcare_qualifying_temporary_absence", period
    )

    # A foster parent needs outside work, but any amount of pay will do. Hours
    # alone can be voluntary, and a trading loss alone does not show continuing
    # work, but hours beside a loss do. An employee on qualifying
    # leave keeps the waiver, which is for the person (SI 2022/1134 reg
    # 16(3)(a)(i); SI 2016/1257 reg 8(2A), which reg 8(4) does not limit).
    has_outside_work = (
        (person("employment_income", period) > 0)
        | (person("self_employment_income", period) != 0)
        | ((person("hours_worked", period) > 0) & (person("trading_loss", period) > 0))
        | on_parental_leave
        | on_carers_leave
        | person("tax_free_childcare_self_employment_start_up_period", period)
    )
    works_without_parental_leave = meets_without_parental_leave | (
        foster_parent & has_outside_work
    )

    # SI 2016/1257 reg 9(3), before December 2022: a working partner on a
    # listed benefit does not count for the other's exception.
    exclusions = list(p.exemption.partner_exclusion_criteria)
    excluded = add(person, period, exclusions) > 0 if exclusions else False
    unable = person(
        "extended_childcare_entitlement_limited_capability_or_specified_benefit",
        period,
    )

    def may_use_exception(within_limit):
        return unable & (within_limit | (not p.exemption.income_limit_applies))

    def all_meet(works):
        return where(
            own_child,
            all_meet_within(own_within_limit, works),
            all_meet_within(within_limit, works),
        )

    def all_meet_within(within_limit, works):
        works = works & within_limit
        # Regs 14(3) and 15(3), or beside someone who meets them, regs 14(4)
        # and 15(4): foster parents can use either, like any parent.
        counts = works & np.logical_not(excluded)
        beside_worker = (person.benunit.sum(counts) - counts) > 0
        meets = works | (may_use_exception(within_limit) & beside_worker)
        return ~person.benunit.any(adult & ~meets)

    # Anyone else's parental leave waives nothing for the child it is for.
    leave_for_child = person("is_child_parental_leave_is_for", period)
    qualifies = where(
        leave_for_child,
        all_meet(current & works_without_parental_leave),
        all_meet(
            current & (works_without_parental_leave | (adult & on_parental_leave))
        ),
    )
    # Regs 14(3)(d) and 15(3)(c) require outside work only for the
    # placement. Fostering is self-employment, so an own child keeps the
    # ordinary result whatever a foster parent answers.
    declined = adult & ~current
    if period.start.year >= 2023 and np.any(declined):
        counted = current | foster_parent
        # A low-paid carer may already qualify through a partner whose job
        # ended. Reg 17(3)(a) lets the carer be the worker instead if the
        # partner qualifies by exception. Recheck both adults below.
        meets_without_parental_leave = meets_without_parental_leave | (
            foster_parent
            & may_use_exception(own_within_limit)
            & person("extended_childcare_entitlement_work_condition", period)
        )
        ordinary = where(
            leave_for_child,
            all_meet(counted & meets_without_parental_leave),
            all_meet(
                counted & (meets_without_parental_leave | (adult & on_parental_leave))
            ),
        )
        qualifies |= own_child & ordinary & person.benunit.any(declined)
    return qualifies
