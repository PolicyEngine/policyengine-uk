from policyengine_uk.model_api import *
from policyengine_uk.utils.childcare import (
    uses_legacy_childcare_inputs,
    working_parent_terms,
)


class extended_childcare_entitlement_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "qualifying child of working parents for the extended childcare entitlement"
    documentation = (
        "A young child for whom working parents can take up the extended "
        "childcare entitlement in at least one of the year's terms: under "
        "compulsory school age and in England (Childcare Act 2016 "
        "s.1(2)(a)-(b)), not looked after by a local authority, and old "
        "enough by the start of a term (SI 2022/1134 regs 13(2) and 27; SI "
        "2016/1257 regs 3(1) and 35 before 1 December 2022; see "
        "extended_childcare_entitlement_term_share) and not yet at school in "
        "that same term: a reception place meets the entitlement "
        "(early_years_term_share_before_school). A child whose birth or "
        "adoption caused a parent's leave (is_child_parental_leave_is_for) "
        "does not qualify while that parent has only the leave to rely on (SI "
        "2022/1134 reg 16(3)(b))."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2016/5/section/1",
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

        not_looked_after = ~person("is_looked_after_by_local_authority", period)

        # Old enough for at least one term: a child reaching the minimum age
        # after the middle of the year can qualify from the spring term.
        #
        # A child in a state-funded or council-funded reception class is
        # still under compulsory school age, but the school place meets the
        # duty: DfE's statutory guidance (April 2026, footnotes 7 and 17,
        # paras A4.8 and C.6) gives no free hours outside it. Childcare Act
        # 2016 s.1(6) splits a child's hours between this entitlement and the
        # universal one, so both stop when it starts school. A child who
        # started school in September 2017, when these hours began, has none.
        if uses_legacy_childcare_inputs(person, period):
            # A supplied share names no terms to compare.
            has_a_term = (
                person("extended_childcare_entitlement_term_share", period) > 0
            ) & (person("early_years_term_share_before_school", period) > 0)
        else:
            has_a_term = np.logical_or.reduce(
                working_parent_terms(person, period, parameters)
            )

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
                (
                    person("adjusted_net_income", period)
                    <= p.extended_childcare_entitlement.income.limit
                )
                | person(
                    "extended_childcare_entitlement_critical_worker_income_exception",
                    period,
                )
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

        return (
            under_compulsory_school_age
            & in_england
            & has_a_term
            & not_looked_after
            & ~leave_waives_nothing
        )
