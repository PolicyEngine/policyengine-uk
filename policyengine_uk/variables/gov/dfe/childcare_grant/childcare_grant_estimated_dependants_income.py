from policyengine_uk.model_api import *


class childcare_grant_estimated_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant dependants' income, estimated"
    documentation = (
        "The model's estimate of the dependants' income that reduces "
        "Childcare Grant. It adds the residual income of the student's "
        "partner, the children's net income "
        "(student_support_child_net_income) and the income entered for "
        "another adult dependant "
        "(adult_dependants_grant_other_adult_income, counted only where "
        "adult_dependants_grant_has_other_adult_dependant is true). Child "
        "maintenance paid to the student counts as the children's income. The "
        "student's own income does not count. The model uses this year's "
        "incomes, where the law uses the tax year two before the academic year."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/42",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47",
    )

    def formula(person, period, parameters):
        return person("student_support_dependants_income", period)
