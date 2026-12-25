from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loans import student_loan_income
from policyengine_uk.variables.gov.hmrc.student_loans.student_loan_plan import (
    StudentLoanPlan,
)


class student_loan_repayment(Variable):
    value_type = float
    entity = Person
    label = "Student loan repayment (modelled)"
    documentation = (
        "Annual student loan repayment calculated from income and plan type. "
        "Repayments are 9% of income above threshold for Plans 1/2/4/5, "
        "and 6% for Postgraduate loans, capped by the outstanding balance "
        "when that balance is available. Plan 5 borrowers repay nothing "
        "before 6 April 2026 (SI 2009/470 reg. 15(2BA) and (2BB)), so the "
        "formula charges them nil for 2025-26 and earlier years. Unearned "
        "income (interest, dividends, rent, miscellaneous income and "
        "contribution-based Jobseeker's Allowance) counts only where it is over "
        "£2,000 in the year, and then all of it does (reg. 29(4)(c)). Incapacity "
        "Benefit and Employment and Support Allowance never count. Payroll "
        "Giving donations do not reduce repayments, as under PAYE (regs. 41 "
        "and 44). Self Assessment takes total income after the donation "
        "(reg. 29(4)). The model does not know who repays that way, so for "
        "those borrowers it can overstate the repayment by up to the "
        "repayment rate times the donation."
    )
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        plan = person("student_loan_plan", period)
        # Net income before Payroll Giving, less benefits in kind, unearned
        # income of up to £2,000, ESA and incapacity benefit (SI 2009/470 regs.
        # 29(4)(c) to (e) and (g), 41).
        income = student_loan_income(person, period, parameters)
        balance = max_(0, person("student_loan_balance", period))
        p = parameters(period).gov.hmrc.student_loans

        # Get threshold based on plan type
        threshold = select(
            [
                plan == StudentLoanPlan.PLAN_1,
                plan == StudentLoanPlan.PLAN_2,
                plan == StudentLoanPlan.PLAN_4,
                plan == StudentLoanPlan.PLAN_5,
                plan == StudentLoanPlan.POSTGRADUATE,
            ],
            [
                p.thresholds.plan_1,
                p.thresholds.plan_2,
                p.thresholds.plan_4,
                p.thresholds.plan_5,
                p.thresholds.postgraduate,
            ],
            default=np.inf,
        )

        rate = person("student_loan_repayment_rate", period)
        uncapped_repayment = rate * max_(0, income - threshold)
        # SI 2009/470 reg. 15(2BA) and (2BB): no Plan 5 repayment is due on or
        # before 5 April 2026.
        repayment_due = (plan != StudentLoanPlan.PLAN_5) | p.repayments_due.plan_5
        uncapped_repayment = where(repayment_due, uncapped_repayment, 0)
        return where(balance > 0, min_(uncapped_repayment, balance), uncapped_repayment)


class has_student_loan(Variable):
    value_type = bool
    entity = Person
    label = "Has student loan"
    documentation = "Whether the person has a student loan."
    definition_period = YEAR

    def formula(person, period, parameters):
        plan = person("student_loan_plan", period)
        return plan != StudentLoanPlan.NONE


class student_loan_interest_rate(Variable):
    value_type = float
    entity = Person
    label = "Student loan interest rate"
    documentation = (
        "Interest rate on the student loan balance for the person's plan, "
        "averaged over the tax year. Plan 2 rates depend on income (RPI to "
        "RPI+3%); the other plans' do not. Caps can hold a Plan 2, Plan 5 or "
        "Postgraduate rate below these."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(person, period, parameters):
        plan = person("student_loan_plan", period)

        # Select rate based on plan type
        return select(
            [
                plan == StudentLoanPlan.PLAN_1,
                plan == StudentLoanPlan.PLAN_2,
                plan == StudentLoanPlan.PLAN_4,
                plan == StudentLoanPlan.PLAN_5,
                plan == StudentLoanPlan.POSTGRADUATE,
            ],
            [
                person("plan_1_interest_rate", period),
                person("plan_2_interest_rate", period),
                person("plan_4_interest_rate", period),
                person("plan_5_interest_rate", period),
                person("postgraduate_interest_rate", period),
            ],
            default=0,
        )
