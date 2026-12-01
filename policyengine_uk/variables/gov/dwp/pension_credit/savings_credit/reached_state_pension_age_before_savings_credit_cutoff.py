from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR


class reached_state_pension_age_before_savings_credit_cutoff(Variable):
    value_type = bool
    entity = Person
    label = "Reached State Pension age before the Savings Credit cutoff"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3",
        "https://www.legislation.gov.uk/ukpga/2002/16/section/3ZA",
    )

    def formula(person, period, parameters):
        cutoff_year = parameters(
            period
        ).gov.dwp.pension_credit.savings_credit.cutoff_year
        months_from_cutoff_to_mid_year = (
            12 * (period.start.year - cutoff_year)
            + MONTHS_FROM_TAX_YEAR_START_TO_MID_YEAR
        )
        return (
            person("months_since_state_pension_age", period)
            > months_from_cutoff_to_mid_year
        )
