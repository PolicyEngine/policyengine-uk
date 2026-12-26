from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    STUDENT_INCOME,
    counted_student_income,
    has_entered_payment,
    monthly_award_before_student_income,
    stands_as_supplied,
    student_income_reduction,
    unearned_income,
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
        # Reconcile the yearly reduction with the same rounded monthly award
        # used to limit the student deduction. Keep the annual calculation for
        # every other family, including those in a mixed simulation.
        monthly = monthly_award_before_student_income(benunit, period, parameters)
        remaining = max_(
            0, monthly * MONTHS_IN_YEAR - np.round(taken_off.astype(np.float64), 2)
        )
        with_student_income = max_(0, maximum_credit - remaining)
        # An entered payment says that student income did not end the award
        # (uc_student_income_reduction), so the rest of the income decides.
        other_income = unearned_income(
            benunit, period, parameters, leave_out=[STUDENT_INCOME]
        ).astype(np.float32)
        without_student_income = min_(
            maximum_credit, earned_income_reduction + other_income
        )
        keeps_award = (taken_off == 0) & has_entered_payment(benunit, period)
        return where(
            student_income > 0,
            where(keeps_award, without_student_income, with_student_income),
            reduction,
        )
