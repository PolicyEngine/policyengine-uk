"""The benefits that qualify a child, and the child's mother, for Healthy
Start, and whom each one covers.

SI 2005/3262 reg 3(3) and SR (NI) 2006/478 reg 4(3) tie the child to each
benefit in that benefit's own terms. Universal Credit and Pension Credit cover
a child the claimant is responsible for under their own rules (paragraph
(3)(f)(i) and (ii)). Income Support, income-based Jobseeker's Allowance and
Child Tax Credit cover a child in the claimant's family (paragraph (3)(e)),
which both sets of regulations define as income-related benefits do (SSCBA
1992 s.137(1); SSCB(NI)A 1992 s.133(1)).

The mother of a child under one has an amount of her own (paragraph (3)(d),
(da) and (db)). The same benefits qualify her, on the same income limits, but
the test is whether the benefit covers her, not whether it covers the child.
"""

from policyengine_uk.model_api import *


def universal_credit_qualifies(person, period, p):
    # Paragraphs (8) and (11): earned income as Chapter 2 of Part 6 of the
    # Universal Credit Regulations 2013 calculates it, joint claimants
    # combined. The work allowance belongs to the award, not to Chapter 2.
    return (person.benunit("universal_credit", period) > 0) & (
        person.benunit("uc_earned_income_before_work_allowance", period)
        <= p.income_limit.universal_credit * MONTHS_IN_YEAR
    )


def child_tax_credit_qualifies(person, period, p):
    return (
        (person.benunit("child_tax_credit", period) > 0)
        & (
            person.benunit("tax_credits_current_year_income", period)
            <= p.income_limit.child_tax_credit
        )
        & no_working_tax_credit(person, period)
    )


def no_working_tax_credit(person, period):
    # Paragraph (7): the four-week run-on does not count as an award.
    return (person.benunit("working_tax_credit", period) <= 0) | person.benunit(
        "working_tax_credit_run_on", period
    )


def child_on_universal_credit(person, period, p):
    # Regulation 4(3) of the Universal Credit Regulations 2013: nobody is
    # responsible for a young person they live with as a couple.
    return (
        universal_credit_qualifies(person, period, p)
        & person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~person("is_uc_claimant", period)
    )


def child_on_pension_credit(person, period):
    return (
        (person.benunit("pension_credit", period) > 0)
        & (person.benunit("child_minimum_guarantee_addition", period) > 0)
        & person("is_child_or_qualifying_young_person_for_pension_credit", period)
    )


def older_benefits_qualify(person, period, p):
    award = (
        (person.benunit("income_support", period) > 0)
        | (person.benunit("claimant_or_partner_jsa_income", period) > 0)
    ) & no_working_tax_credit(person, period)
    return award | child_tax_credit_qualifies(person, period, p)


def child_on_older_benefits(person, period, p):
    return older_benefits_qualify(person, period, p) & person(
        "is_child_or_young_person_for_legacy_benefits", period
    )


def mother_on_universal_credit(person, period, p):
    # Paragraph (3)(da): entitled herself, or the responsibility of someone
    # who is.
    return child_on_universal_credit(person, period, p) | (
        universal_credit_qualifies(person, period, p)
        & person("is_uc_single_or_joint_claimant", period)
    )


def mother_on_pension_credit(person, period):
    # Paragraph (3)(db): the award includes the amount for a child, and is
    # hers, her partner's or that of someone responsible for her.
    return child_on_pension_credit(person, period) | (
        (person.benunit("pension_credit", period) > 0)
        & (person.benunit("child_minimum_guarantee_addition", period) > 0)
        & person("is_claimant_or_partner", period)
    )


def mother_on_older_benefits(person, period, p):
    # Paragraph (3)(d): she or a member of her family has the award. Working
    # Tax Credit in the benefit unit is the claimant's or partner's, so it does
    # not affect an award that another adult has in her own right.
    claimant_or_partner = person("is_claimant_or_partner", period)
    own_award = ~claimant_or_partner & (
        person("is_on_income_support", period)
        | person("is_on_income_based_jsa", period)
    )
    return (
        child_on_older_benefits(person, period, p)
        | (older_benefits_qualify(person, period, p) & claimant_or_partner)
        | own_award
    )
