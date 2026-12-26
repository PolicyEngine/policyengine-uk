from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence

# Every way a person can be entered as a student for the awards that read the
# assessed income. Courses default to maintenance_loan_in_higher_education.
STUDENT_EVIDENCE = (
    "maintenance_loan_in_higher_education",
    "maintenance_loan_eligible",
    "adult_dependants_grant_course_eligible",
    "parents_learning_allowance_course_eligible",
    "childcare_grant_full_time_student",
    "travel_grant_abroad_placement",
    "travel_grant_clinical_placement",
)


def without_own_pay(person, period, income):
    """An income that counts the student's net_income, less their own pay."""
    own_pay = person("maintenance_loan_student_own_pay", period)
    rest = max_(0, whole_pence(income - own_pay)) / 100
    return where(own_pay > 0, rest, income)


class maintenance_loan_student_own_pay(Variable):
    value_type = float
    entity = Person
    label = "Student's own pay left out of the assessed household income"
    documentation = (
        "The part of a student's net_income that is their own pay from employment. "
        "Student finance leaves out 'any remuneration for work done during any academic "
        "year of the eligible student's course' (Education (Student Support) Regulations "
        "2011 Sch 4 para 4(1)(a)). The model takes all the year's pay to be for such work. "
        "Employment expenses, payroll giving and trade loss relief come off the pay first, "
        "so nothing is deducted twice. Self-employed profits, statutory sick, maternity and "
        "paternity pay and benefits in kind are not included, so they still count. "
        "It is zero for anyone who is not a student."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        student = add(person, period, STUDENT_EVIDENCE) > 0
        # taxable_employment_income is after expenses and payroll giving.
        pay = person("taxable_employment_income", period)
        for other in (
            "employment_benefits",
            "benefits_in_kind",
            "trade_loss_relief_against_general_income",
        ):
            pay = pay - person(other, period)
        # A net income that is entered can be less than the pay.
        counted = min_(pay, person("net_income", period))
        # Less than half a penny is left over from 32-bit subtraction.
        return where(student & (whole_pence(counted) > 0), counted, 0)
