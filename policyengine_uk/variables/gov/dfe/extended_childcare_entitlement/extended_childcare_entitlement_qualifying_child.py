from policyengine_uk.model_api import *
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
        "s.1(2)(a)-(b)), not looked after by a local authority except for eligible foster children, and old "
        "enough by the start of a term (SI 2022/1134 regs 13(2) and 27; SI "
        "2016/1257 regs 3(1) and 35 before 1 December 2022; see "
        "extended_childcare_entitlement_term_share), and not yet at school "
        "for all of them: a reception place meets the entitlement "
        "(early_years_term_share_before_school). A child whose birth or "
        "adoption caused a parent's leave (is_child_parental_leave_is_for) "
        "does not qualify while that parent has only the leave to rely on (SI "
        "2022/1134 reg 16(3)(b))."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2016/5/section/1",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/9",
        "https://www.legislation.gov.uk/uksi/2018/794/made",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/13",
        "https://www.legislation.gov.uk/uksi/2022/1134/regulation/16",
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
        meets_without_parental_leave = (
            claimant_or_partner
            & (
                on_carers_leave
                | person("tax_free_childcare_self_employment_start_up_period", period)
                | (
                    person("in_work", period)
                    & person(
                        "extended_childcare_entitlement_meets_minimum_income", period
                    )
                )
            )
            & (
                person("adjusted_net_income", period)
                <= p.extended_childcare_entitlement.income.limit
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
        carer = claimant_or_partner & person(
            "foster_parent_work_agreed_for_free_hours", period
        )
        if np.any(carer):
            ordinary = ~person.benunit.any(
                claimant_or_partner
                & ~person("extended_childcare_entitlement_work_condition", period)
            )
            foster_work = foster_work_conditions(
                person,
                period,
                p.extended_childcare_entitlement,
                claimant_or_partner,
                carer,
            )
            # SI 2022/1134 reg 16(3)(a)(i) applies to the person from
            # 30 March 2023, so all terms from April 2023 include own children.
            own_work = foster_work if period.start.year >= 2023 else ordinary
            placement_qualifies = where(
                not_looked_after,
                ~person.benunit.any(carer) | own_work,
                (foster_term_fraction(person, period, parameters) > 0) & foster_work,
            )

        return (
            under_compulsory_school_age
            & in_england
            & meets_minimum_age
            & placement_qualifies
            & (before_school > 0)
            & ~leave_waives_nothing
        )


def foster_work_conditions(person, period, p, adults, carer):
    # Each confirmed foster parent needs outside work but no minimum.
    # Regs 14 and 15 keep the cap for each of them.
    within_limit = person("adjusted_net_income", period) <= p.income.limit
    partner = adults & ~carer
    # A non-fostering partner needs qualifying work or the existing
    # reg 15(4) exception, now also beside a low-paid foster parent.
    exclusions = list(p.exemption.partner_exclusion_criteria)
    excluded = (
        person.benunit.any(carer & (add(person, period, exclusions) > 0))
        if exclusions
        else False
    )
    exempt = (
        person(
            "extended_childcare_entitlement_limited_capability_or_specified_benefit",
            period,
        )
        & (within_limit | (not p.exemption.income_limit_applies))
        & np.logical_not(excluded)
    )
    partner_meets = (
        person("extended_childcare_entitlement_work_condition", period) | exempt
    )
    return person.benunit.any(carer) & ~person.benunit.any(
        (carer & ~within_limit) | (partner & ~partner_meets)
    )
