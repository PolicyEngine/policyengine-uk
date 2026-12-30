from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.can_claim_tax_credits_before_uc import (
    new_working_age_claim_before_uc,
)


class income_support_eligible(Variable):
    value_type = bool
    entity = BenUnit
    label = "Whether eligible for Income Support"
    documentation = (
        "SSCBA 1992 s.124(1) sets the conditions for the claimant and, for "
        "some of them, the claimant's partner. Before Universal Credit opens "
        "in Northern Ireland either adult in a hand-entered family claiming "
        "all entitlements can make a new claim absent a report (SR 2017/190 "
        "art 24). Otherwise no new claims for Income "
        "Support can be made, and a partner who takes over an award makes a "
        "new claim, so the claimant is the one of the claimant and partner "
        "who has the existing award. The model takes that to be whichever of "
        "them reports Income Support (income_support_reported); if both do, "
        "either can be the claimant. The bar on new claims (UC (Transitional "
        "Provisions) Regs 2014 reg 6A(1)) is in force from 25 July 2022; the "
        "model otherwise applies this reading in every year. The "
        "claimant must be under the "
        "qualifying age for State Pension Credit, fall within a prescribed "
        "category the model covers (a carer, a lone parent of a young child, "
        "or a single claimant with a child placed by a local authority or "
        "for adoption), not "
        "be engaged in remunerative work (16 hours a week or more, unless a "
        "carer) and not be entitled to Employment and Support Allowance or "
        "Jobseeker's Allowance. The partner must not be engaged in "
        "remunerative work (24 hours a week or more, unless a carer). Neither "
        "the claimant nor the partner may be entitled to income-related ESA "
        "or income-based JSA: the model reads their award from "
        "claimant_or_partner_esa_income and claimant_or_partner_jsa_income, "
        "as the means tests and passports do. The other member of a couple "
        "may not be entitled to State Pension Credit, which the model takes "
        "to be so where the couple meets the Pension Credit age conditions "
        "and would claim it. An adult in the benefit unit who is neither the "
        "claimant nor the partner (such as a non-dependent adult) does not "
        "affect eligibility, with a declared exception for a stored "
        "esa_income or jsa_income that is not the formula's own result and "
        "for which no claimant-or-partner award is entered. Whether entered "
        "directly or replaced by a reform (including one that scales it), "
        "such a value is read through the reported awards when it equals "
        "what they give (the award after the benefit's screen, or their "
        "plain total, to within half a penny after rounding to the precision "
        "it is stored in), and is otherwise taken to be the claimant's or "
        "partner's. So another member's report can change how such a value "
        "is read. A claimant-or-partner award entered directly, or set by the "
        "disable_simulated_benefits reform, is read as it stands. Worked out "
        "from a stored award, an award within half a penny of zero never "
        "bars the claim."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/124",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/4ZA",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/5",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/6",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/1B",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/1B/paragraph/2",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/1B/paragraph/2A",
        "https://www.legislation.gov.uk/uksi/1987/1968/regulation/4",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/6A",
    )

    def formula(benunit, period, parameters):
        IS = parameters(period).gov.dwp.income_support
        person = benunit.members
        # SSCBA s.124(1) names the claimant and, in paras (c), (f), (g) and
        # (h), the other member of a couple; nobody else in the benefit unit.
        claimant_or_partner = person("is_claimant_or_partner", period)
        # No new claims for Income Support can be made (Universal Credit
        # (Transitional Provisions) Regs 2014 reg 6A(1)). A couple choose
        # which of them claims (Claims and Payments Regs 1987 reg 4(3)), but a
        # partner who takes over an award does so by claiming (reg 4(4)), so
        # the claimant is whichever of them has the existing award. The model
        # takes that to be the claimant or partner who reports Income Support.
        # Reg 6A was inserted from 25 July 2022 (SI 2022/752); the model
        # excepts Northern Ireland before UC under SR 2017/190 art 24.
        has_award = claimant_or_partner & (
            person("income_support_reported", period) > 0
        )
        new_claim = new_working_age_claim_before_uc(benunit, period) & ~benunit.any(
            has_award
        )
        # s.124(1)(e), reg 4ZA and Sch 1B: the claimant falls within a
        # prescribed category. The model covers three of them. Para 1 is a
        # lone parent responsible for a child under 5; Schedule 1B para 1
        # says "under 5", and the model retains the existing inclusive
        # comparison pending a separate decision on the annual-age model.
        # Para 2 is "a single claimant or a lone parent with whom a child is
        # placed" by a local authority or voluntary organisation, and para 2A
        # the same where an adoption agency places the child for adoption. A
        # child is under 16 (SSCBA s.137(1)). The model's test is a member
        # under 16 placed with the family
        # (is_child_or_young_person_placed_with_family): a looked-after child
        # or one placed for adoption. The looked-after flag also marks a
        # child living away in a local authority's care, whom para 2 does not
        # cover, and the model cannot tell the two apart. Para 4 is a carer.
        # Preserve the annual inclusive approximation for continuing awards.
        age = benunit("youngest_child_age_for_legacy_benefits", period)
        limit = IS.eligibility.lone_parent_youngest_child_age_limit
        young_child = where(new_claim, age < limit, age <= limit)
        lone_parent_with_young_child = benunit("is_lone_parent", period) & young_child
        placed_child = (
            person("is_child_or_young_person_placed_with_family", period)
            & person("is_child_for_child_benefit", period)
            & ~claimant_or_partner
        )
        single_with_placed_child = benunit("is_single", period) & benunit.any(
            placed_child
        )
        prescribed_category = person("is_carer_for_benefits", period) | benunit.project(
            lone_parent_with_young_child | single_with_placed_child
        )
        # s.124(1)(aa): the claimant has not attained the qualifying age for
        # State Pension Credit (SPCA 2002 s.1(6)). A partner over that age
        # does not bar the claim by that alone; s.124(1)(g) bars it only if
        # the other member of the couple is entitled to State Pension Credit
        # (on_pension_credit below).
        under_qualifying_age = ~person(
            "has_attained_state_pension_credit_qualifying_age", period
        )
        # s.124(1)(c): neither the claimant nor the other member of a couple
        # is engaged in remunerative work: paid work of at least 16 hours a
        # week for the claimant (IS Regs 1987 reg 5(1)) and 24 for the
        # partner (reg 5(1A)). A person to whom Sch 1B para 4 applies, a carer,
        # is not treated as engaged in it, whether claimant or partner
        # (reg 6(4)(c)). The partner's threshold applies to whoever is not
        # the claimant, so it is tested for each candidate claimant against
        # the other member of the couple.
        WORK = IS.eligibility.remunerative_work
        hours = person("income_support_remunerative_work_hours", period)
        not_treated_as_working = person("is_carer_for_benefits", period)
        works_as_claimant = ~not_treated_as_working & (hours >= WORK.claimant_hours)
        works_as_partner = (
            claimant_or_partner
            & ~not_treated_as_working
            & (hours >= WORK.partner_hours)
        )
        other_member_works = (
            benunit.project(benunit.sum(works_as_partner)) - works_as_partner
        ) > 0
        # s.124(1)(f): the claimant is not entitled to a jobseeker's allowance
        # of either kind. Income-based JSA is tested below for both of them.
        no_contributory_jsa = person("jsa_contrib", period) <= 0
        # s.124(1)(h): the claimant is not entitled to an employment and
        # support allowance of either kind. One worked out from entered facts
        # counts even where a pension reduces the payment to nil ...
        no_contributory_esa = (person("esa_contrib", period) <= 0) & ~person(
            "has_assessed_esa_contrib_award", period
        )
        claimant = (
            (has_award | (claimant_or_partner & benunit.project(new_claim)))
            & prescribed_category
            & under_qualifying_age
            & no_contributory_esa
            & no_contributory_jsa
            & ~works_as_claimant
            & ~other_member_works
        )
        # ... and the other member of a couple is not entitled to an
        # income-related allowance. An income-related allowance covers the
        # couple, so it bars Income Support whichever of them has it. The
        # claimant's and partner's award is claimant_or_partner_esa_income,
        # which every reader of it shares (the benefit cap through
        # award_of_couple). On the formula's award it is the
        # award on their own reports after esa_income's screen
        # (esa_income_eligible); on the plain total of the reports it is the
        # plain total of theirs; on any other stored esa_income it is that
        # value. An award within half a penny of zero, stored or worked out,
        # is no award (claimant_or_partner_award): a stored zero never bars
        # the claim, and nor does the float residual of about £0.000002 left
        # by reports that exactly match the tariff income. A value entered for
        # it directly, or set for each year by disable_simulated_benefits, is
        # read as it stands.
        income_related_esa = benunit("claimant_or_partner_esa_income", period) > 0
        # s.124(1)(f): neither the claimant nor the other member of a couple
        # is, and the couple are not, entitled to an income-based jobseeker's
        # allowance, read the same way through claimant_or_partner_jsa_income
        # (the screen is jsa_income_eligible).
        income_based_jsa = benunit("claimant_or_partner_jsa_income", period) > 0
        # s.124(1)(g): the other member of a couple is not entitled to State
        # Pension Credit. Entitlement needs a claim (SSAA 1992 s.1). Reading the
        # Pension Credit amount here would be circular (Pension Credit income
        # counts working tax credit, whose income counts Income Support), so a
        # couple is taken to be on Pension Credit where it meets the Pension
        # Credit age conditions and would claim it. That leaves out Pension
        # Credit's means test: a couple the means test would refuse Pension
        # Credit is still treated as on it, so Income Support is barred where it
        # could be payable but Pension Credit would not be.
        on_pension_credit = benunit(
            "meets_pension_credit_age_conditions", period
        ) & benunit("would_claim_pc", period)
        capital = benunit("income_support_assessable_capital", period)
        return (
            benunit.any(claimant)
            & ~on_pension_credit
            & ~income_related_esa
            & ~income_based_jsa
            & (capital <= IS.means_test.capital.limit)
        )
