from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loan_interest import (
    apply_market_rate_cap,
    average_over_tax_year,
    standard_interest_rate,
)


class postgraduate_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Postgraduate loan interest rate"
    documentation = (
        "Interest rate for Postgraduate loans (Master's and Doctoral). "
        "Per Regulation 21B: 'RPI plus 3%'. "
        "Unlike Plan 2, this rate applies regardless of income. RPI is the "
        "rise to the March before the academic year. Caps apply in some "
        "months, and the value is the average over the tax year."
    )
    definition_period = YEAR
    unit = "/1"
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21B",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/20BA",
    ]

    def formula(person, period, parameters):
        additional_rate = parameters(
            period
        ).gov.hmrc.student_loans.interest_rates.postgraduate_additional_rate
        gov = person.simulation.tax_benefit_system.parameters.gov
        caps = gov.hmrc.student_loans.interest_rates

        def monthly_rate(date):
            rate = standard_interest_rate(gov, date) + additional_rate
            rate = min_(rate, caps.plan_2_and_postgraduate_cap(date))
            return apply_market_rate_cap(rate, gov, date)

        return average_over_tax_year(monthly_rate, period)
