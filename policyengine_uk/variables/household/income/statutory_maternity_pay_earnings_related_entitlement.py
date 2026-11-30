from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import (
    statutory_maternity_pay_for_weeks,
)


class statutory_maternity_pay_earnings_related_entitlement(Variable):
    label = "Statutory Maternity Pay earnings-related entitlement"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/166"
    documentation = "Pays 90% of normal weekly earnings for up to six payable weeks."

    def formula_2015(person, period, parameters):
        earnings = person("statutory_maternity_pay_average_weekly_earnings", period)
        weekly_rate = 0.9 * max_(earnings.astype(float), 0)
        weeks = person("statutory_maternity_pay_earnings_related_weeks", period)
        amount = statutory_maternity_pay_for_weeks(weekly_rate, weeks, 6)
        return where(person("statutory_maternity_pay_eligible", period), amount, 0)
