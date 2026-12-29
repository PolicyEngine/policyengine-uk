from policyengine_uk.model_api import *


class uc_student_income(Variable):
    value_type = float
    entity = Person
    label = "Student income for Universal Credit"
    documentation = (
        "Student income that Universal Credit counts as unearned income "
        "(Universal Credit Regulations 2013 reg. 66(1)(e)). Reg. 71 divides "
        "the countable loan and grant for the course year by the assessment "
        "periods in which the student has student income and deducts £110 "
        "from each, and reg. 6(1) rounds the result to the nearest penny. The "
        "model reads the loan and grant from "
        "student_loan_counted_for_benefits and "
        "student_grant_counted_for_benefits and the number of periods from "
        "uc_student_income_assessment_periods. It counts a whole course year "
        "in the model year. uc_student_income_reduction gives what it takes "
        "off the award, period by period. Whether a student can get Universal "
        "Credit is a separate test (meets_uc_education_condition)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/66",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/69",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/70",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/66",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test

        # Each counts as at least nil, so one is never set against the other.
        # Recover the entered pennies separately before float32 addition can
        # lose a half-penny tie in the monthly amount.
        def pennies(name):
            amount = person(name, period).astype(np.float64)
            return np.rint(max_(0, amount) * 100).astype(np.int64)

        yearly_pence = pennies("student_loan_counted_for_benefits") + pennies(
            "student_grant_counted_for_benefits"
        )
        periods = person("uc_student_income_assessment_periods", period).astype(
            np.int64
        )
        # Reg. 71 steps 3 and 4: (amount / periods - 110) in each period, to
        # the penny (reg. 6(1); in Northern Ireland reg. 7(1)).
        divisor = max_(periods, 1)
        disregard = np.rint(p.student_income_disregard * 100)
        monthly_pence = (yearly_pence + divisor // 2) // divisor
        return max_(0, periods) * max_(0, monthly_pence - disregard) / 100
