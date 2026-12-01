from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
)


class meets_savings_credit_age_requirement(Variable):
    value_type = bool
    entity = Person
    label = "whether the person reached State Pension Age before the Savings Credit cutoff year"
    documentation = (
        "Whether the person attained State Pension age before 6 April of the "
        "Savings Credit cutoff year and has attained the minimum age."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2002/16/section/3"

    def formula(person, period, parameters):
        # State Pension Credit Act 2002 s.3(1)(a): the claimant "has attained
        # pensionable age before 6 April 2016 and has attained the age of 65".
        p = parameters(period).gov.dwp.pension_credit.savings_credit
        reached_before_cutoff = person(
            "reached_state_pension_age_before_savings_credit_cutoff", period
        )
        # The exact age on 6 October, from the same instant of birth as State
        # Pension age.
        age_in_months = grid_month(period.start.year, 10) - birth_instant(
            person, period
        )
        return reached_before_cutoff & (age_in_months >= 12 * p.minimum_age)
