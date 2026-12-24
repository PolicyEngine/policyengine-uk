from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loan_interest import (
    apply_market_rate_cap,
    average_over_tax_year,
    standard_interest_rate,
)
from policyengine_uk.utils.student_loans import student_loan_income
import numpy as np


class plan_2_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Plan 2 student loan interest rate"
    documentation = (
        "Income-contingent interest rate for Plan 2 student loans. "
        "RPI only below lower threshold, tapered to RPI+3% at upper threshold. "
        "This is the rate for a UK borrower whose course has ended: a borrower "
        "still on the course is charged RPI+3% at any income, which the model "
        "does not cover. "
        "RPI is the rise to the March before the academic year. Caps apply in "
        "some months, and the value is the average over the tax year."
    )
    definition_period = YEAR
    unit = "/1"
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/21A",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/20BA",
    ]

    def formula(person, period, parameters):
        # Interest income is the repayment income (SI 2009/470 reg. 21A(11)),
        # which leaves out benefits in kind (regs. 29(4)(e) and 41).
        income = student_loan_income(person, period)
        p = parameters(period).gov.hmrc.student_loans
        gov = person.simulation.tax_benefit_system.parameters.gov
        caps = gov.hmrc.student_loans.interest_rates

        # Per Regulation 21AB, lower interest threshold = repayment threshold
        # Below lower: RPI only; above upper: RPI + 3%; between: linear taper
        taper_fraction = np.clip(
            (income - p.thresholds.plan_2)
            / (p.interest_rates.plan_2.upper_threshold - p.thresholds.plan_2),
            0,
            1,
        )
        additional_rate = p.interest_rates.plan_2.additional_rate * taper_fraction

        def monthly_rate(date):
            rate = standard_interest_rate(gov, date) + additional_rate
            # Reg. 21A(4A) caps only the rates above RPI.
            capped = min_(rate, caps.plan_2_and_postgraduate_cap(date))
            rate = where(additional_rate > 0, capped, rate)
            return apply_market_rate_cap(rate, gov, date)

        return average_over_tax_year(monthly_rate, period)
