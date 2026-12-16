from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.whole_pence import pence_rounded_down


class carers_allowance_weekly_earnings_above_limit(Variable):
    value_type = float
    entity = Person
    label = "weekly earnings above the Carer's Allowance earnings limit"
    documentation = (
        "How far the person's weekly net earnings exceed the Carer's Allowance "
        "earnings limit, or zero at or below it. The law tests the preceding "
        "week. The model divides annual net earnings by 52 and disregards any "
        "fraction of a penny in the weekly amount (regulation 5). Any excess "
        "means the person is gainfully employed. Where the Budget 2026 "
        "earnings taper applies, the excess reduces the weekly award."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="The Social Security (Invalid Care Allowance) Regulations 1976 reg. 8(1)",
            href="https://www.legislation.gov.uk/uksi/1976/409/regulation/8",
        ),
        dict(
            title="Social Security Benefit (Computation of Earnings) Regulations 1996 reg. 5",
            href="https://www.legislation.gov.uk/uksi/1996/2745/regulation/5",
        ),
    ]

    def formula(person, period, parameters):
        limit = parameters(period).gov.dwp.carers_allowance.earnings_limit
        annual = exact_amount(person("carers_allowance_earnings", period))
        weekly_pence = pence_rounded_down(annual * 100 / WEEKS_IN_YEAR)
        return max_(0, weekly_pence - np.round(limit * 100, 6)) / 100
