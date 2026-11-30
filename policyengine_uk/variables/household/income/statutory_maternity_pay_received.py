from policyengine_uk.model_api import *


class statutory_maternity_pay_received(Variable):
    label = "Statutory Maternity Pay received"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    documentation = "Uses the calculated payment where earnings, employment and payable weeks are supplied. Uses the reported payment for incomplete claims and for qualifying tax years before 2015."

    def formula(person, period, parameters):
        return person("statutory_maternity_pay", period)

    def formula_2015(person, period, parameters):
        qualifying_year = person("statutory_maternity_pay_qualifying_tax_year", period)
        has_supported_year = (qualifying_year == 0) | (qualifying_year >= 2015)
        has_earnings = (
            person("statutory_maternity_pay_average_weekly_earnings", period) >= 0
        )
        has_work = person("statutory_maternity_pay_employment_weeks", period) >= 0
        has_leave = (
            person("statutory_maternity_pay_earnings_related_weeks", period) >= 0
        ) | (person("statutory_maternity_pay_standard_rate_weeks", period) >= 0)
        return where(
            has_supported_year & has_earnings & has_work & has_leave,
            person("statutory_maternity_pay_earnings_related_entitlement", period)
            + person("statutory_maternity_pay_standard_rate_entitlement", period),
            person("statutory_maternity_pay", period),
        )
