from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import (
    average_weekly_earnings,
    payments,
)


class statutory_maternity_pay_calculated(Variable):
    value_type = float
    entity = Person
    label = "Statutory Maternity Pay worked out from entered facts"
    documentation = (
        "Enter zero for this year's Maternity Allowance to calculate maternity "
        "pay if an earlier allowance would carry forward. A positive allowance "
        "blocks calculation for the whole year. For separate periods enter both "
        "actual annual amounts. "
        "The year's Statutory Maternity Pay for one birth, from the entered "
        "average weekly earnings, qualifying year, continuous employment "
        "and weeks. Earnings and employment can carry forward. "
        "The annual calculation uses one flat rate "
        "for the whole tax year. The April increase can take effect on a "
        "different date from the start of the tax year. Enter the actual "
        "annual amount in statutory_maternity_pay if this affects payment."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/166",
        "https://www.legislation.gov.uk/ukpga/1992/7/section/162",
        "https://www.legislation.gov.uk/uksi/1986/1960/regulation/28",
    )

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.hmrc.statutory_maternity_pay
        earnings = average_weekly_earnings(
            person, "statutory_maternity_pay", period, parameters
        )
        # Annual inputs cannot establish separate pregnancies or weeks.
        earnings_related = where(
            person("maternity_allowance", period) > 0, 0, earnings * p.earnings_share
        )
        return payments(
            earnings_related,
            person("statutory_maternity_pay_earnings_related_weeks", period),
            p.maximum_weeks.earnings_related,
        ) + payments(
            min_(earnings_related, p.flat_rate),
            person("statutory_maternity_pay_later_weeks", period),
            p.maximum_weeks.later,
        )
