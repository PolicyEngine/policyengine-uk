from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import statutory_pay_for_weeks


class statutory_paternity_pay_entitlement(Variable):
    label = "Annual Statutory Paternity Pay entitlement"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2818/regulation/2",
        "https://www.legislation.gov.uk/uksi/2002/2818/regulation/4",
    )
    documentation = "Pays the lower of 90% of normal weekly earnings and the April standard rate for up to two payable weeks."

    def formula_2015(person, period, parameters):
        april = f"{period.start.year}-04-30"
        standard_rate = parameters(
            april
        ).gov.hmrc.statutory_paternity_pay.standard_weekly_rate
        earnings = person("statutory_paternity_pay_average_weekly_earnings", period)
        weeks = person("statutory_paternity_pay_leave_weeks", period)
        weekly_rate = min_(0.9 * max_(earnings.astype(float), 0), standard_rate)
        return where(
            person("statutory_paternity_pay_eligible", period),
            statutory_pay_for_weeks(weekly_rate, weeks, 2),
            0,
        )
