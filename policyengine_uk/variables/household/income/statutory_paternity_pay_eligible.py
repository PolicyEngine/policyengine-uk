from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import (
    meets_statutory_pay_qualifying_conditions,
)


class statutory_paternity_pay_eligible(Variable):
    label = "Eligibility for Statutory Paternity Pay"
    entity = Person
    definition_period = YEAR
    value_type = bool
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA"
    documentation = "Checks continuous employment, the qualifying-year lower earnings limit and the supplied claim conditions."

    def formula_2015(person, period, parameters):
        return meets_statutory_pay_qualifying_conditions(
            parameters,
            period,
            person("statutory_paternity_pay_qualifying_tax_year", period),
            person("statutory_paternity_pay_average_weekly_earnings", period),
            person("statutory_paternity_pay_employment_weeks", period),
        ) & person("statutory_paternity_pay_meets_other_conditions", period)
