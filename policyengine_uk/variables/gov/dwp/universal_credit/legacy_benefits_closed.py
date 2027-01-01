from policyengine_uk.model_api import *


def can_hold_own_tax_credits(person, period):
    """Pupils and trainees of 16 to 19 who aren't the claimant or partner.

    Their reported tax credits are an award of their own (Tax Credits Act
    2002 s. 3(3), SI 2002/2007 reg. 3 rule 4 Cases D and F). A child under
    16 can't claim, so a report there is the family's.
    """
    return (
        person(
            "meets_qualifying_young_person_age_condition_for_child_tax_credit", period
        )
        & person(
            "meets_qualifying_young_person_education_or_training_condition_for_child_tax_credit",
            period,
        )
        & ~person("is_claimant_or_partner", period)
    )


def family_reports_working_tax_credit(benunit, period):
    """Whether the family reports Working Tax Credit beside its pupils' own.

    Child Tax Credit needs no such test: an award says that a child lives in
    the home (Tax Credits Act 2002 s. 8(1)), whoever in the family has it.
    """
    person = benunit.members
    amounts = person("working_tax_credit_reported", period)
    own = can_hold_own_tax_credits(person, period)
    return (benunit.sum(amounts) > 0) & (benunit.sum(amounts * ~own) > 0)


def moves_working_age_awards(reports, pension_age_route, mixed_age_couple):
    """Whether closing a working-age legacy award moves its owners.

    Income Support, income-based JSA and income-related ESA are working-age
    benefits; the rules ending legacy awards on a Universal Credit claim do
    not apply to a single claimant, or joint claimants both, over the
    qualifying age for State Pension Credit (SI 2014/1230 reg 8(2B)), and a
    family on Pension Credit is not moved.
    """
    on_pension_credit = reports("pension_credit_reported")
    wholly_pension_age = pension_age_route & ~mixed_age_couple
    return ~on_pension_credit & ~wholly_pension_age


def legacy_award_is_closed(
    reports, pension_age_route, mixed_age_couple, dwp, esa_income_abolished
):
    """Existing annual migration proxy for one award's owners.

    This preserves the model's programme closure dates and Pension Credit
    exceptions. It does not simulate notices, deadlines or run-on periods.
    esa_income_abolished says the owners report an income-related ESA award
    whose claim has nothing left payable (esa_income_payable_share is 0).
    """
    on_pension_credit = reports("pension_credit_reported")
    # A tax credit closure notice sent to Pension Credit, not Universal
    # Credit, a family on Pension Credit, or one on Child Tax Credit but
    # not Working Tax Credit that meets the Pension Credit age conditions
    # (single, both pension age, or a protected mixed-age couple; SI
    # 2019/167 art. 3A(1)). Every other tax credit family, including a
    # pension-age one on Working Tax Credit (SI 2014/1230 reg 60A), got a
    # Universal Credit migration notice (reg 44).
    pension_credit_route = on_pension_credit | (
        pension_age_route & ~reports("working_tax_credit_reported")
    )
    tax_credits_closed = (
        reports("child_tax_credit_reported", "working_tax_credit_reported")
        & (not dwp.tax_credits.active)
        & ~pension_credit_route
    )
    income_support_closed = reports("income_support_reported") & (
        not dwp.income_support.active
    )
    jsa_income_closed = reports("jsa_income_reported") & (not dwp.JSA.income.active)
    # Income-related ESA closes once its abolition leaves none of a claim
    # payable: from 2027-28, after the abolition reached every remaining
    # award on 1 July 2026, or 1 October 2026 in Northern Ireland (SI
    # 2025/1148 art. 3A; SR 2025/176 art. 3A). A claim saved for an
    # appointee does not close.
    working_age_closed = income_support_closed | jsa_income_closed
    return tax_credits_closed | (
        (working_age_closed | esa_income_abolished)
        & moves_working_age_awards(reports, pension_age_route, mixed_age_couple)
    )


class legacy_benefits_closed(Variable):
    value_type = bool
    entity = BenUnit
    label = "Moved off legacy benefits onto the Universal Credit route"
    documentation = (
        "Annual proxy for whether DWP has moved the claimant and partner off "
        "their legacy means-tested "
        "benefits towards Universal Credit because one they report has closed: "
        "tax credits from 6 April 2025, and Income Support and income-based "
        "Jobseeker's Allowance from 1 April 2026 (their active parameters). "
        "The migration notice covers all the family's legacy awards, so they "
        "all end: on a Universal Credit claim, or at the notice's deadline if "
        "the family does not claim. Housing Benefit for specified or "
        "temporary accommodation survives the deadline (SI 2014/1230 reg "
        "46(2); housing_benefit_eligible). Families DWP sent to Pension Credit "
        "instead are excluded: those on Pension Credit, and those on Child Tax "
        "Credit but not Working Tax Credit that meet the Pension Credit age "
        "conditions. Pension-age and protected mixed-age families on Working "
        "Tax Credit are included; Income Support and income-based JSA "
        "closures do not move a wholly pension-age family. Income-related "
        "Employment and Support Allowance joins this list from 2027-28: the "
        "Secretary of State appointed 1 July 2026 (the Department for "
        "Communities, 1 October 2026 in Northern Ireland) for its abolition "
        "to reach every remaining award, so from then a reported claim has "
        "nothing left payable "
        "(esa_income_payable_share is 0), unless an appointee saving keeps "
        "it. The same Pension Credit and pension-age exceptions apply. In "
        "2026-27 a family whose award the abolition reaches can claim "
        "Universal Credit (claims_uc_at_legacy_closure) but is not moved. "
        "Housing Benefit joins this list when the model ends its working-age "
        "awards. Reports by other benefit-unit members do not close or "
        "shield this award. This annual proxy does not model actual notices, "
        "deadlines or run-on periods."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/44",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/46",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/60A",
        "https://www.legislation.gov.uk/uksi/2019/167/article/3A",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/33",
        "https://www.legislation.gov.uk/uksi/2025/1148/article/3A",
        "https://www.legislation.gov.uk/nisr/2025/176/article/3A",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        owners = person("is_claimant_or_partner", period)

        def reports(*variables):
            amounts = sum(person(name, period) for name in variables)
            return benunit.sum(amounts * owners) > 0

        esa_income_abolished = benunit.any(
            owners
            & (person("esa_income_reported", period) > 0)
            & (person("esa_income_payable_share", period) <= 0)
        )
        return legacy_award_is_closed(
            reports,
            benunit("meets_pension_credit_age_conditions", period),
            benunit("is_mixed_age_couple", period),
            parameters(period).gov.dwp,
            esa_income_abolished,
        )
