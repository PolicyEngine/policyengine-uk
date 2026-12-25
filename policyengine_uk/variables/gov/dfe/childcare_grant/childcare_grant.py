from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members
from policyengine_uk.utils.stated_heads import stated_heads


class childcare_grant(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant"
    documentation = (
        "Student Finance England Childcare Grant for full-time undergraduates "
        "with dependent children. The model aggregates nonnegative annual "
        "childcare_expenses on eligible children in the benefit unit, applies "
        "the coverage rate and caps payment at the annual award balance. "
        "The balance uses 52 weekly maxima and accounts for any supplied "
        "dependants' income assessment. Without weekly expense timing the "
        "model applies the weekly maximum over the whole year. "
        "The model counts every age-eligible dependent child, even one "
        "with no charges. Counting a second child can raise both the maximum "
        "and the income thresholds. Use the assessed result when this count "
        "matches the number the student declares for all 52 weeks of care. "
        "Exclude hours that free childcare entitlements cover. "
        "For a single claimant, set would_claim_childcare_grant to false "
        "for the other parent. It defaults to true for each person. If both "
        "claim, the model pays the eldest eligible parent using that "
        "parent's assessment. When their balance reaches zero, the other "
        "parent can become the payee. Between two of the same age, the model "
        "pays the one with the larger award, then the head of the family. "
        "But where both parents are students who claim and both have an "
        "assessment entered (childcare_grant_assessed_dependants_income), "
        "each assessment counts the children, so regulation 47(5) halves "
        "each parent's grant and both are paid. Student partners can agree "
        "on one claimant instead: enter the assessment for that parent only, "
        "or set would_claim_childcare_grant to false for the other."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "childcare_grant_eligible"
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/45",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
        "https://www.practitioners.slc.co.uk/media/2156/sfe-grants-for-dependants-ay2627-v30.pdf#page=33",
        "https://www.practitioners.slc.co.uk/media/2156/sfe-grants-for-dependants-ay2627-v30.pdf#page=45",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.childcare_grant
        eligible_child = person("childcare_grant_child_eligible", period)
        child_costs = max_(person("childcare_expenses", period), 0)
        childcare_expenses = person.benunit.sum(where(eligible_child, child_costs, 0))

        covered_expenses = childcare_expenses * p.coverage_rate
        award_balance = person("childcare_grant_award_balance", period)
        family_award = min_(covered_expenses, award_balance)
        eligible_parent = person("childcare_grant_eligible", period)
        # Reg. 47(5): one half where the partner is an eligible student too and
        # their support takes account of their dependants. Their own grant can
        # still be nil, where the income in their assessment is too high.
        assessed_student = (
            person("would_claim_childcare_grant", period)
            & person("is_parent", period)
            & person("childcare_grant_full_time_student", period)
            & person("childcare_grant_student_finance_eligible", period)
            & (person("childcare_grant_assessed_dependants_income", period) >= 0)
        )
        both_assessed = person.benunit.sum(assessed_student) >= 2
        halved = both_assessed & assessed_student & eligible_parent
        receives_family_award = (
            rank_members(
                person,
                period,
                eligible_parent,
                -person("age", period),
                -family_award,
                *stated_heads(person, period),
            )
            == 0
        )
        single_claimant = receives_family_award & ~both_assessed
        return where(halved, family_award / 2, where(single_claimant, family_award, 0))
