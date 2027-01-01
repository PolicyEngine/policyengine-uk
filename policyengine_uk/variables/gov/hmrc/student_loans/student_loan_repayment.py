from policyengine_uk.model_api import *
from policyengine_uk.utils.student_loans import payroll_repayment, student_loan_income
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
        "when that balance is available. Nothing is due on a Plan 2 loan before "
        "6 April 2016, on a postgraduate loan before 6 April 2019 (SI 2009/470 "
        "reg. 15(2C) as it stood in 2015 and 2018) or on a Plan 5 loan before "
        "6 April 2026 (reg. 15(2BA) and (2BB)), so the formula charges nil for "
        "the years before. Nor is anything due on a Plan 2 loan in a tax year for "
        "which in_plan_2_course_period is answered yes (reg. 15(2)): only "
        "deductions that are entered count then. "
        "The model assumes one job and twelve equal months of Class 1 "
        "earnings when estimating payroll deductions, with each month's "
        "deduction cut to a whole pound (regs. 41 and 44). Pensions, savings, "
        "dividends and rent don't count for payroll. A tax return works out a figure on the "
        "year's total income, pay included (reg. 29(4)), less pension "
        "contributions that get tax relief. The borrower pays what that figure is "
        "above the payroll deductions (reg. 31(1)(b)). Where those are more they "
        "stand, because only a borrower whose earnings for the year are within the "
        "threshold can have them back (reg. 20(4)). So the year's repayment is the "
        "larger of the two. Nothing is taken from the pay of an off-payroll worker "
        "with a deemed employer, so theirs is the return's figure alone. Where "
        "student_loan_payroll_deductions is entered, that is what payroll took. On "
        "a return, unearned income (interest, dividends, rent, "
        "miscellaneous income and contribution-based Jobseeker's Allowance) "
        "counts only where it is over £2,000 in the year, and then all of it "
        "does. Until 2024-25 the profit of a UK furnished holiday let "
        "(uk_furnished_holiday_let_profit) always counts and isn't part of "
        "that £2,000 (reg. 29(4)(c) and (5)(b)). Incapacity Benefit and Employment and Support Allowance never "
        "count. student_loan_repaid_through_tax_return says whom the model takes "
        "to file; enter files_tax_return for anyone else who does."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/15",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/20",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/29",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/31",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/44",
        "https://www.gov.uk/hmrc-internal-manuals/employment-status-manual/esm10019",
    ]

    def formula(person, period, parameters):
        plan = person("student_loan_plan", period)
        # Total income for a borrower who files a tax return, and Class 1
        # earnings for any other (SI 2009/470 regs. 29(4) and 41).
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
        # The deemed employer of an off-payroll worker (ITEPA 2003 Part 2 Chapter
        # 10) takes no deductions.
        chapter = person("owned_company_intermediary_earnings_chapter", period)
        has_deemed_employer = chapter == chapter.possible_values.CHAPTER_10
        on_p60 = person("student_loan_payroll_deductions", period)
        # SI 2009/470 reg. 15(2): nothing is due before the 6 April after the
        # borrower completes or leaves the course.
        on_course = (plan == StudentLoanPlan.PLAN_2) & (
            person("in_plan_2_course_period", period) == 1
        )
        through_payroll = select(
            [
                plan == StudentLoanPlan.NONE,
                on_p60 >= 0,
                has_deemed_employer | on_course,
            ],
            [0, on_p60, 0],
            default=payroll_repayment(rate, person, period, threshold),
        )
        # A return adds what its figure is above the payroll deductions (reg.
        # 31(1)(b)). Deductions that are more than its figure stand: they are paid
        # back only where the year's earnings are within the threshold (reg.
        # 20(4)), and equal months take nothing from those.
        uncapped_repayment = where(
            person("student_loan_repaid_through_tax_return", period) & ~on_course,
            max_(rate * max_(0, income - threshold), through_payroll),
            through_payroll,
        )
        # SI 2009/470 reg. 15: no repayment is due before 6 April 2016 on Plan 2,
        # 2019 on a postgraduate loan ((2C) as it stood) and 2026 on Plan 5 ((2BA)).
        repayment_due = select(
            [
                plan == StudentLoanPlan.PLAN_2,
                plan == StudentLoanPlan.PLAN_5,
                plan == StudentLoanPlan.POSTGRADUATE,
            ],
            [
                p.repayments_due.plan_2,
                p.repayments_due.plan_5,
                p.repayments_due.postgraduate,
            ],
            default=True,
        )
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
