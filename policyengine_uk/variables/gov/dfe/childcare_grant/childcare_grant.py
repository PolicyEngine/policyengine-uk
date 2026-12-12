from policyengine_uk.model_api import *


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
        "The model pays the eldest eligible student parent using that "
        "parent's assessment. The family can receive less than if the "
        "younger parent claimed. Use this result for a single claimant "
        "who matches the model's choice. Student partners can agree on "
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
        family_award = min_(covered_expenses, award_balance)
        eligible_parent = person("childcare_grant_eligible", period)
        receives_family_award = (
            person.get_rank(
                person.benunit, -person("age", period), condition=eligible_parent
            )
            == 0
        )
        return where(receives_family_award, family_award, 0)
