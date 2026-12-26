from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    AWARD_TOTALS,
    award_and_student_income,
    counted_student_income,
    has_entered_payment,
    stands_as_supplied,
)


class uc_student_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "Reduction of the Universal Credit award for student income"
    documentation = (
        "The amount that student income takes off the year's Universal Credit "
        "award, before the benefit cap. Student income counts only in the "
        "assessment periods that uc_student_income_assessment_periods gives "
        "(Universal Credit Regulations 2013 reg. 68(1)), and it can take no "
        "more than the award in each (reg. 22(1)). So an award that student "
        "income ends in term time is still paid in the other periods. The "
        "model takes the family's other circumstances to be the same in every "
        "period. Where both members of a couple are students, their periods "
        "begin together unless uc_student_income_first_assessment_period says "
        "otherwise. Nil "
        "where a caller supplies uc_unearned_income, uc_income_reduction or "
        "universal_credit_pre_benefit_cap, which stand as supplied: student "
        "income takes nothing off them. Nil too where a caller supplies a "
        "payment of Universal Credit and student income would use up the "
        "award in every period: the payment says that there is one. For a family that does not claim "
        "Universal Credit, this is what student income would take off the "
        "award if it claimed: nothing is taken from it in fact."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/22",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71",
    )

    def formula(benunit, period, parameters):
        if not (counted_student_income(benunit, period, parameters) > 0).any():
            return benunit.empty_array()
        if stands_as_supplied(benunit, period, AWARD_TOTALS):
            return benunit.empty_array()
        award, income = award_and_student_income(benunit, period, parameters)
        reduction = min_(award, income).sum(axis=0)
        ended = (income >= award).all(axis=0)
        return where(ended & has_entered_payment(benunit, period), 0, reduction)
