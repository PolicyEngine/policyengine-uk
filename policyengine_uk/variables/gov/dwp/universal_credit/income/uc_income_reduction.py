from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_suspension import suspended_months
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    award_before_student_income,
    counted_student_income,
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
        reduction = min_(maximum_credit, total_reduction)
        student_income = benunit.sum(
            counted_student_income(benunit, period, parameters)
        )
        suspended = suspended_months(parameters, period) > 0
        if not suspended and not (student_income > 0).any():
            return reduction
        # While the minimum income floor is suspended, and for families with
        # student income, the award is the sum of its assessment periods.
        # Every other family keeps the annual calculation, including those in
        # a mixed simulation.
        before = award_before_student_income(benunit, period, parameters)
        # Student income counts only in some assessment periods, so it takes off
        # the year's award what it takes off in those periods.
        # Beside a supplied award uc_student_income_reduction is nil, but this
        # still shows the reduction the model works out.
        if not (student_income > 0).any():
            taken_off = benunit.empty_array()
        elif stands_as_supplied(benunit, period, ["universal_credit_pre_benefit_cap"]):
            taken_off = student_income_reduction(benunit, period, parameters)
        else:
            taken_off = benunit("uc_student_income_reduction", period)
        remaining = max_(0, before - np.round(taken_off.astype(np.float64), 2))
        by_period = max_(0, maximum_credit - remaining)
        return where(suspended | (student_income > 0), by_period, reduction)
