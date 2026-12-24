from policyengine_uk.model_api import *


class childcare_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant dependants' income"
    documentation = (
        "The dependants' income that reduces Childcare Grant when no "
        "assessment is entered in childcare_grant_assessed_dependants_income. "
        "This can be set explicitly in simulations. The estimate adds the "
        "residual income of the student's partner to the children's income "
        "after Income Tax and National Insurance. Child maintenance paid to "
        "the student counts as the children's income. The student's own "
        "income does not count. The model uses this year's incomes, where "
        "the law uses the tax year two before the academic year. It does "
        "not see the income of adult dependants other than a partner."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
    )

    def formula(person, period, parameters):
        is_child = person("is_dependent_child_for_student_support", period)
        child_net_income = max_(
            0,
            person("total_income", period)
            - person("income_tax", period)
            - person("national_insurance", period),
        )
        maintenance = max_(0, person("maintenance_income", period))
        child_income = where(is_child, child_net_income + maintenance, 0)
        # The person's own income comes off: a student can live as a
        # dependent child in their parents' benefit unit.
        other_children_income = person.benunit.sum(child_income) - child_income
        return (
            person("dependants_grants_partner_income", period)
            + other_children_income
            + maintenance
        )
