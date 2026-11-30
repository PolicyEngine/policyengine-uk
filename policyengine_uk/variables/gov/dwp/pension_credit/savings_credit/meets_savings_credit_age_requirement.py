from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR,
    birth_instant,
    grid_month,
)


class meets_savings_credit_age_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Savings Credit minimum age and pensionable age cut-off"
    documentation = (
        "The person attained pensionable age before 6 April of the cut-off "
        "year and reached the minimum age by 6 October of the model year. "
        "The current parameters set the cut-off at 6 April 2016 and the "
        "minimum age at 65."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2002/16/section/3"

    def formula(person, period, parameters):
        # State Pension Credit Act 2002 s.3(1)(a): the claimant "has attained
        # pensionable age before 6 April 2016 and has attained the age of 65".
        p = parameters(period).gov.dwp.pension_credit.savings_credit
        months_from_cutoff_to_mid_year = (
            12 * (period.start.year - p.cutoff_year)
            + MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
        )
        reached_before_cutoff = (
            person("months_since_state_pension_age", period)
            > months_from_cutoff_to_mid_year
        )
        # The exact age on 6 October, from the same instant of birth as State
        # Pension age.
        age_in_months = grid_month(period.start.year, 10) - birth_instant(
            person, period
        )
        return reached_before_cutoff & (age_in_months >= 12 * p.minimum_age)
