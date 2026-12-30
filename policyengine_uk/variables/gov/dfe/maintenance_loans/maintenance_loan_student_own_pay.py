from policyengine_uk.model_api import *
from policyengine_uk.utils.student_income import income_before_reliefs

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


class maintenance_loan_student_own_pay(Variable):
    value_type = float
    entity = Person
    label = "Student's own pay left out of the assessed household income"
    documentation = (
        "The part of a student's income that is their own pay from employment. "
        "Student finance leaves out 'any remuneration for work done during any academic "
        "year of the eligible student's course' (Education (Student Support) Regulations "
        "2011 Sch 4 para 4(1)(a)). The model takes all the year's pay to be for such work. "
        "Pay for a time when the student is released from work to attend the course counts by law, "
        "and no input tells it apart: enter maintenance_loan_household_income instead. "
        "The pay is the amount after employment expenses and payroll giving. Self-employed profits, "
        "statutory sick, maternity and paternity pay and benefits in kind are not included, so they still count. "
        "It is zero for anyone who is not a student."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4"

    def formula(person, period, parameters):
        student = add(person, period, STUDENT_EVIDENCE) > 0
        # taxable_employment_income is after expenses and payroll giving.
        pay = person("taxable_employment_income", period)
        for other in ("employment_benefits", "benefits_in_kind"):
            pay = pay - person(other, period)
        # An income that is entered can be less than the pay.
        counted = min_(pay, income_before_reliefs(person, period, parameters))
        return where(student, max_(0, counted), 0)
