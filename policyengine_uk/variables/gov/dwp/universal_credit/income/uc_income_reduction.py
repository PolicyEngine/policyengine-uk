from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    counted_student_income,
    income_reduction_without_student_income,
    stands_as_supplied,
    student_income_reduction,
)


class uc_income_reduction(Variable):
    value_type = float
    entity = BenUnit
    label = "reduction from income for Universal Credit"
    definition_period = YEAR
    unit = GBP
    defined_for = "is_uc_eligible"

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.universal_credit.means_test
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = p.reduction_rate * earned_income
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        total_reduction = earned_income_reduction + unearned_income_reduction
        reduction = min_(
            maximum_credit,
            total_reduction,
        )
        student_income = benunit.sum(
            counted_student_income(benunit, period, parameters)
        )
        if not (student_income > 0).any():
            return reduction
        # Student income counts only in some assessment periods, so it takes off
        # the year's award what it takes off in those periods.
        # Beside a supplied award uc_student_income_reduction is nil, but this
        # still shows the reduction the model works out.
        if stands_as_supplied(benunit, period, ["universal_credit_pre_benefit_cap"]):
            taken_off = student_income_reduction(benunit, period, parameters)
        else:
            taken_off = benunit("uc_student_income_reduction", period)
        with_student_income = min_(
            maximum_credit,
            income_reduction_without_student_income(benunit, period, parameters)
            + taken_off,
        )
        # Where student income uses up the award in every period, 32-bit storage
        # can leave a fraction of a penny. That is not an award.
        with_student_income = where(
            maximum_credit - with_student_income < 0.005,
            maximum_credit,
            with_student_income,
        )
        return where(student_income > 0, with_student_income, reduction)
