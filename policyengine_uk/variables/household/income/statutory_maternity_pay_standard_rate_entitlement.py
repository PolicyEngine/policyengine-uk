from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import (
    statutory_maternity_pay_for_weeks,
)


class statutory_maternity_pay_standard_rate_entitlement(Variable):
    label = "Statutory Maternity Pay standard-rate entitlement"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/166"
    documentation = "Pays the lower of 90% of normal weekly earnings and the April standard rate for up to 33 payable weeks."

    def formula_2015(person, period, parameters):
        earnings = person("statutory_maternity_pay_average_weekly_earnings", period)
        weekly_rate = 0.9 * max_(earnings.astype(float), 0)
        april = f"{period.start.year}-04-30"
        standard_rate = parameters(
            april
        ).gov.hmrc.statutory_maternity_pay.standard_weekly_rate
        weekly_rate = min_(weekly_rate, standard_rate)
        weeks = person("statutory_maternity_pay_standard_rate_weeks", period)
        amount = statutory_maternity_pay_for_weeks(weekly_rate, weeks, 33)
        return where(person("statutory_maternity_pay_eligible", period), amount, 0)
