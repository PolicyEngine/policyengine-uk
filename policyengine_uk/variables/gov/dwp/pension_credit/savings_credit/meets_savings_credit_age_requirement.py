from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_instant, grid_month
from policyengine_uk.utils.pension_credit import (
    reached_spa_before_savings_credit_cutoff,
)


class meets_savings_credit_age_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Savings Credit age requirement"
    documentation = (
        "Whether the person has attained the minimum age and, from 2016, "
        "attained State Pension age before the Savings Credit cutoff."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3/enacted",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
    )

    def formula_2003(person, period, parameters):
        minimum_age = parameters(
            f"{period.start.year}-10-06"
        ).gov.dwp.pension_credit.savings_credit.minimum_age
        age_in_months = grid_month(period.start.year, 10) - birth_instant(
            person, period
        )
        return age_in_months >= 12 * minimum_age

    def formula_2016(person, period, parameters):
        meets_minimum_age = meets_savings_credit_age_requirement.formula_2003(
            person, period, parameters
        )
        return meets_minimum_age & reached_spa_before_savings_credit_cutoff(
            person, period, parameters
        )
