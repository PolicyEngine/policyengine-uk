from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import september_amount
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    AWARD_TOTALS,
    counted_student_income,
    stands_as_supplied,
    student_income_reduction,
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
        "period. Where both members of a couple are students, it takes the "
        "shorter of their two sets of periods to fall within the longer. Nil "
        "where a caller supplies uc_unearned_income, uc_income_reduction or "
        "universal_credit_pre_benefit_cap, which stand as supplied: student "
        "income takes nothing off them. For a family that does not claim "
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
        split = september_amount(benunit, period, "uc_student_income_reduction")
        if split is not None:
            return split
        return student_income_reduction(benunit, period, parameters)
