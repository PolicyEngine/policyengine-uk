from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loan_interest import (
    average_over_tax_year,
    standard_interest_rate,
)


class plan_1_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Plan 1 student loan interest rate"
    documentation = (
        "Interest rate for Plan 1 student loans (pre-2012 England/Wales). "
        "In each month it is the lower of the rise in RPI to the March before "
        "the academic year and the Bank of England base rate + 1%. The value "
        "is the average over the tax year. The base rate is a calendar-year "
        "average, so the value can differ from the average of the rates "
        "charged, by up to 0.13 percentage points in 2015-16 to 2025-26."
    )
    definition_period = YEAR
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/2009/470/regulation/21"

    def formula(person, period, parameters):
        margin = parameters(
            period
        ).gov.hmrc.student_loans.interest_rates.plan_1.boe_margin
        gov = person.simulation.tax_benefit_system.parameters.gov
        return average_over_tax_year(
            lambda date: min_(
                standard_interest_rate(gov, date), gov.boe.base_rate(date) + margin
            ),
            period,
        )
