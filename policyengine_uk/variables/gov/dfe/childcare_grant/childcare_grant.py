import numpy as np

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
        "prefers a supplied assessment to a missing one. With matching "
        "assessments or neither entered, it prefers the stated family head, "
        "then the household head. With two different assessments it retains "
        "the first listed. The model does not split grants under regulation "
        "47(5), which depends on partner status and whether the partner's "
        "student support takes account of dependants."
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
        income = person("childcare_grant_assessed_dependants_income", period)
        assessed = eligible_parent & (income >= 0)
        # Keep the existing order for distinct assessments. Choosing by head
        # in that case could change the amount paid to the family.
        different = person.benunit.min(
            where(assessed, income, np.inf)
        ) < person.benunit.max(where(assessed, income, -1))
        receives_family_award = (
            rank_members(
                person,
                period,
                eligible_parent,
                -person("age", period),
                ~assessed,
                where(different, np.arange(person.count), 0),
                *stated_heads(person, period),
            )
            == 0
        )
        return where(receives_family_award, family_award, 0)
