from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.childcare_grant._tax_free_childcare import (
    share_of_year_under_tax_free_childcare,
)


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
        "The grant is not paid while the family has a Tax-Free Childcare "
        "declaration for any child. A family with a top-up is taken to have "
        "one for as long as the scheme is open to any of its children (or, "
        "if every top-up rests on a disability benefit, to a child with a "
        "top-up), and for four months more: the last declaration period runs on for up to "
        "five months, and the model does not hold the day it ends. The "
        "charges are spread evenly over the year, so the rest of the year "
        "keeps its share of the grant. A family that entered fewer declaration periods than a "
        "whole year's gets no grant with a top-up, because the number does "
        "not say which part of the year is left. "
        "For a single claimant, set would_claim_childcare_grant to false "
        "for the other parent. It defaults to true for each person. If both "
        "claim, the model pays the eldest eligible parent using that "
        "parent's assessment. When their balance reaches zero, the other "
        "parent can become the payee. For equally old eligible parents, "
        "person order can change both the payee and the amount. "
        "Use the assessed result only for a single claimant. "
        "Student partners can agree on "
        "one claimant. If they cannot agree, the Student Loans Company "
        "splits the award, which the model does not simulate."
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
        # Regulation 47(2A) to (2BA) pay the year's grant for the share of its
        # days on which the student qualifies. Regulation 45(3B) leaves out
        # those in an entitlement period of Tax-Free Childcare.
        qualifying_share = 1 - share_of_year_under_tax_free_childcare(
            person.benunit, period, parameters
        )
        family_award = min_(covered_expenses, award_balance) * qualifying_share
        eligible_parent = person("childcare_grant_eligible", period)
        receives_family_award = (
            person.get_rank(
                person.benunit, -person("age", period), condition=eligible_parent
            )
            == 0
        )
        return where(receives_family_award, family_award, 0)
