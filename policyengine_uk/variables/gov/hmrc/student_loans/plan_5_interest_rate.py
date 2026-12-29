from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loan_interest import (
    apply_market_rate_cap,
    average_over_tax_year,
    standard_interest_rate,
)


class plan_5_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Plan 5 student loan interest rate"
    documentation = (
        "Plan 5 covers eligible courses in England starting on or after "
        "1 August 2023. Interest starts when any part of the loan is paid. "
        "The rate resets on 1 September and has no income addition. RPI is "
        "the rise to the March before the academic year. A cap applies in some "
        "months, and the value is the average over the tax year."
    )
    definition_period = YEAR
    unit = "/1"
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/3E",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21C",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/20BA",
    ]

    def formula(person, period, parameters):
        gov = person.simulation.tax_benefit_system.parameters.gov
        return average_over_tax_year(
            lambda date: apply_market_rate_cap(
                standard_interest_rate(gov, date), gov, date
            ),
            period,
        )
