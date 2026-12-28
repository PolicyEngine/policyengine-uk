from policyengine_uk.model_api import *


class adult_dependants_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Dependants' income for Adult Dependants' Grant"
    documentation = (
        "Income of the student's partner, adult dependants and children used for the Adult Dependants' Grant "
        "assessment. This can be set explicitly in simulations. The student's own income does not count."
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
