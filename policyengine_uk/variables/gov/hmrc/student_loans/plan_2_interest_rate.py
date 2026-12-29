from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.student_loan_interest import (
    apply_market_rate_cap,
    average_over_tax_year,
    plan_2_interest_income,
    standard_interest_rate,
)
import numpy as np


class plan_2_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Plan 2 student loan interest rate"
    documentation = (
        "Income-contingent interest rate for Plan 2 student loans. "
        "RPI only below lower threshold, tapered to RPI+3% at upper threshold. "
        "Before 6 April 2016, RPI only at any income. "
        "This is the rate for a UK borrower from the tax year after the one in "
        "which they complete or leave the course. Until that tax year ends, the "
        "law charges RPI+3% at any income. Answer yes or no to "
        "in_plan_2_course_period to apply these rules. Without an answer "
        "the previous estimate applies, on total income and older thresholds. "
        "With an answer the income is the one repayments are worked out on: "
        "Class 1 earnings, or total income for a borrower whom the model takes "
        "to file a tax return (reg. 21A(11)). "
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
        p = parameters(period).gov.hmrc.student_loans
        gov = person.simulation.tax_benefit_system.parameters.gov
        caps = gov.hmrc.student_loans.interest_rates

        # Per Regulation 21AB, lower interest threshold = repayment threshold
        # Below lower: RPI only; above upper: RPI + 3%; between: linear taper
        rates = p.interest_rates.plan_2
        name = "in_plan_2_course_period"
        answer = person(name, period)
        if not is_supplied_input(person, name, period, answer):
            answer = person.filled_array(-1)
        in_course_period = answer == 1
        after_course = answer == 0
        # Interest income is the repayment income (SI 2009/470 reg. 21A(11)),
        # for a borrower who files a tax return and for one who doesn't. Without
        # an answer the earlier estimate stays whole, with its own income.
        income = plan_2_interest_income(
            person, period, parameters, in_course_period | after_course
        )
        lower = p.thresholds.plan_2
        higher = where(
            after_course, rates.post_course_upper_threshold, rates.upper_threshold
        )
        taper_fraction = np.clip((income - lower) / (higher - lower), 0, 1)
        maximum = where(
            after_course, rates.post_course_additional_rate, rates.additional_rate
        )
        additional_rate = where(
            in_course_period,
            rates.course_period_additional_rate,
            maximum * taper_fraction,
        )
        bears_more_than_rpi = in_course_period | (income > lower)

        def monthly_rate(date):
            rate = standard_interest_rate(gov, date) + additional_rate
            # Reg. 21A(4A) covers borrowers in the course period (para. (2)(a))
            # and those with income above the lower threshold. It leaves out the
            # rate at or below that threshold (para. (2)(b)(i)).
            capped = min_(rate, caps.plan_2_and_postgraduate_cap(date))
            rate = where(bears_more_than_rpi, capped, rate)
            return apply_market_rate_cap(rate, gov, date)

        return average_over_tax_year(monthly_rate, period)
