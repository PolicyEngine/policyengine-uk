from policyengine_uk.model_api import *
from policyengine_uk.utils.partly_entered_inputs import (
    entered_or_worked_out,
    switched_off,
)
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class income_support_applicable_amount(Variable):
    value_type = float
    entity = BenUnit
    label = "Applicable amount of Income Support"
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
    )

    def formula(benunit, period, parameters):
        IS = parameters(period).gov.dwp.income_support
        amounts = IS.amounts
        younger_age = benunit("youngest_claimant_or_partner_age", period)
        older_age = benunit("eldest_claimant_or_partner_age", period)
        younger_under_18 = younger_age < amounts.age_threshold.younger
        younger_under_25 = younger_age < amounts.age_threshold.older
        older_under_18 = older_age < amounts.age_threshold.younger
        has_children = benunit(
            "is_responsible_for_child_or_young_person_for_legacy_benefits", period
        )
        single = benunit("is_single", period)
        single_under_25 = single & ~has_children & younger_under_25
        single_over_25 = single & ~has_children & ~younger_under_25
        lone_young = single & has_children & younger_under_18
        lone_old = single & has_children & ~younger_under_18
        couple_young = ~single & older_under_18
        couple_mixed = ~single & ~older_under_18 & younger_under_18
        couple_old = ~single & ~younger_under_18
        # Retain the existing simplified couple rates. Schedule 2 para 1(3)
        # has higher child/own-right qualification branches (a), (e), and a
        # lower rate for an 18-24 claimant with an under-18 partner (f).
        # Those distinctions require a separate allowance-policy change.
        personal_allowance_weekly = select(
            [
                single_under_25,
                single_over_25,
                lone_young,
                lone_old,
                couple_young,
                couple_mixed,
                couple_old,
            ],
            [
                amounts.amount_16_24,
                amounts.amount_over_25,
                amounts.amount_lone_16_17,
                amounts.amount_lone_over_18,
                amounts.amount_couples_16_17,
                amounts.amount_couples_age_gap,
                amounts.amount_couples_over_18,
            ],
        )
        personal_allowance = personal_allowance_weekly * WEEKS_IN_YEAR
        # IS Regs 1987 Sch 2 Part III: the pension-age HB and CTR schedules
        # never apply to Income Support.
        premiums = benunit("working_age_benefits_premiums", period)
        # The shared premiums count a commercial lodger and a resident
        # landlord as non-dependants, and regulation 3(2A) does not. A total
        # that was entered stands, and one that a reform switches off is zero.
        total = "working_age_benefits_premiums"
        if not (
            is_supplied_input(benunit, total, period, premiums)
            or switched_off(benunit, total, period)
        ):
            shared = benunit("severe_disability_premium", period)
            severe = entered_or_worked_out(
                benunit, "income_support_severe_disability_premium", period
            )
            premiums = where(severe != shared, premiums - shared + severe, premiums)
        # Sch 2 paras 11 and 12(1)(a)(i). Keep the shared HB and CTR
        # premium unchanged and never give the disability premium twice.
        extra = benunit("income_support_disability_premium", period) - benunit(
            "disability_premium", period
        )
        premiums = premiums + extra
        return personal_allowance + premiums
