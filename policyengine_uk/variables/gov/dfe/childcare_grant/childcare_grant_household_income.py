from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_household_income import (
    sponsor_assessment,
)
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan_living_arrangement import (
    student_parent_in_family,
)


class childcare_grant_household_income(Variable):
    value_type = float
    entity = Person
    label = "Childcare Grant household income"
    documentation = (
        "Household-income proxy for the Childcare Grant cutoff when no "
        "statutory dependants' income assessment is supplied. This can be "
        "set explicitly in simulations and defaults to the maintenance loan "
        "household income proxy. A student parent whose family holds a second "
        "eligible child keeps the older estimate, because the grant would also "
        "count a brother or sister of the student."
    )
    definition_period = YEAR
    unit = GBP
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        income = person("maintenance_loan_household_income", period)
        if supplied_input(person, "maintenance_loan_household_income", period) is None:
            # The grant pays for every child in the unit. In the grandparents'
            # unit another child can be a sibling, so keep the old cutoff.
            several = person.benunit("childcare_grant_eligible_children", period) > 1
            previous, _, _ = sponsor_assessment(person, period, parameters)
            income = where(
                several & student_parent_in_family(person, period), previous, income
            )
        return income
