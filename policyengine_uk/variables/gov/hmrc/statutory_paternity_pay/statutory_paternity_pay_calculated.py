from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import (
    average_weekly_earnings,
    payments,
)


class statutory_paternity_pay_calculated(Variable):
    value_type = float
    entity = Person
    label = "Statutory Paternity Pay worked out from entered facts"
    documentation = (
        "The year's Statutory Paternity Pay for one birth, from the entered "
        "average weekly earnings, qualifying year, continuous employment "
        "and weeks. Earnings and employment can carry forward. "
        "The annual calculation uses one flat rate "
        "for the whole tax year. The April increase can take effect on a "
        "different date from the start of the tax year. Enter the actual "
        "annual amount in statutory_paternity_pay if this affects payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/2818/regulation/2",
        "https://www.legislation.gov.uk/uksi/2002/2818/regulation/4",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/167ZE",
    )

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.hmrc.statutory_paternity_pay
        earnings = average_weekly_earnings(
            person, "statutory_paternity_pay", period, parameters
        )
        return payments(
            min_(earnings * p.earnings_share, p.flat_rate),
            person("statutory_paternity_pay_paid_weeks", period),
            p.maximum_weeks,
        )
