from policyengine_uk.model_api import *


class adult_dependants_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Dependants' income for Adult Dependants' Grant"
    documentation = (
        "The partner's and adult dependants' residual income plus dependent "
        "children's net income for regulation 47. Enter this total to override "
        "the estimate. The student's own income is excluded here. Household "
        "income for the separate contribution comes from maintenance_loan_household_income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        # Preserve the care-leaver override without letting an entry for
        # one of them displace another student's calculated income.
        return where(
            person("maintenance_loan_care_leaver", period),
            person("adult_dependants_grant_dependants_income", period),
            person("student_support_dependants_income", period),
        )
