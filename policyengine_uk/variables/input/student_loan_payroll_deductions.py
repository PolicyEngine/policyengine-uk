from policyengine_uk.model_api import *


class student_loan_payroll_deductions(Variable):
    value_type = float
    entity = Person
    label = "Student loan deductions on the person's P60s"
    documentation = (
        "What employers took from the person's pay for a student or postgraduate "
        "loan in the tax year, less anything paid back. It is on the P60 or the last "
        "payslip of each job; add them up. Zero means that nothing was taken. A "
        "negative amount, such as the default of -1, means that nobody entered it: "
        "the model then takes the year's pay to come from one job in twelve equal "
        "months, after the course ended, or, for an off-payroll worker with a deemed "
        "employer, that nothing was taken. Most workers have one job. Enter it for "
        "someone with two jobs, pay by the week, uneven pay such as a bonus, a course "
        "that hasn't ended (on Plan 2, in_plan_2_course_period does this too), or an ordinary job beside off-payroll work: their "
        "repayment can be wrong without it, for pay by the week by up to £52 a year. It changes nothing for other people, and each tax year "
        "needs its own: an entry for one year doesn't stand in another. The amount "
        "stays as entered when pay or the rules change, so marginal tax rates and "
        "reforms leave out what payroll would then take. To model such a change, "
        "enter the new amount, or leave this out and use the model's estimate."
    )
    definition_period = YEAR
    default_value = -1
    unit = GBP
    reference = [
        "https://www.gov.uk/repaying-your-student-loan/how-you-repay",
        "https://www.legislation.gov.uk/uksi/2009/470/regulation/44",
    ]

    def formula(person, period, parameters):
        # P60s are for one tax year, so an entry must not carry over to the next.
        return person.filled_array(-1)
