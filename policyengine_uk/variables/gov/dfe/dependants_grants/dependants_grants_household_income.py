from policyengine_uk.model_api import *


class dependants_grants_household_income(Variable):
    value_type = float
    entity = Person
    label = "Household income for the grants for dependants contribution"
    documentation = (
        "The household income that decides a student parent's contribution "
        "to the grants for dependants: the student's unearned taxable income "
        "and their partner's residual income, less an amount for each "
        "dependent child. Student Finance England states this figure in its "
        "assessment, and it can be entered here. The estimate treats all of "
        "the student's wages and trading profits as pay for work during the "
        "academic year, which the law leaves out. Parents' income never "
        "counts, because a student who cares for a child is independent."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4",
        "https://www.practitioners.slc.co.uk/media/2155/sfe-assessing-financial-entitlement-ay2627-v20.pdf#page=44",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.dependants_grants.contribution
        other_pension_relief = person("pension_contributions_relief", period) - person(
            "net_pay_pension_relief", period
        )
        unearned_income = max_(
            0,
            person("net_income_before_trade_loss_relief", period)
            - person("taxable_employment_income", period)
            - person("taxable_self_employment_income", period)
            - other_pension_relief,
        )
        partner_income = person("dependants_grants_partner_income", period)
        is_child = person("is_dependent_child_for_student_support", period)
        dependent_children = person.benunit.sum(is_child) - is_child
        return max_(
            0,
            unearned_income + partner_income - p.child_deduction * dependent_children,
        )
