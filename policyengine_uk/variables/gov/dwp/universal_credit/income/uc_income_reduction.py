from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_september import period_total, september_amount
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    counted_student_income,
    monthly_award_before_student_income,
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
        split = september_amount(benunit, period, "uc_income_reduction")
        if split is not None:
            return split
        p = parameters(period).gov.dwp.universal_credit.means_test
        earned_income = benunit("uc_earned_income", period)
        earned_income_reduction = p.reduction_rate * earned_income
        unearned_income_reduction = benunit("uc_unearned_income", period)
        maximum_credit = benunit("uc_maximum_amount", period)
        total_reduction = earned_income_reduction + unearned_income_reduction
        reduction = annual_reduction(
            benunit,
            period,
            parameters,
            maximum_credit,
            total_reduction,
            unearned_income_reduction,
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
        before = (
            period_total(benunit, period, monthly)
            if monthly.ndim == 2
            else monthly * MONTHS_IN_YEAR
        )
        remaining = max_(0, before - np.round(taken_off.astype(np.float64), 2))
        with_student_income = max_(0, maximum_credit - remaining)
        return where(student_income > 0, with_student_income, reduction)


def annual_reduction(
    benunit,
    period,
    parameters,
    maximum_credit,
    total_reduction,
    unearned_income_reduction,
):
    p = parameters(period).gov.dwp.universal_credit.means_test
    annual = min_(maximum_credit, total_reduction)
    suspended = p.minimum_income_floor.suspended_months
    # Only a partial suspension needs two earnings calculations.
    if not 0 < suspended < MONTHS_IN_YEAR:
        return annual

    claimants = benunit.members("is_uc_assessed_claimant", period)
    actual = add_for_members(
        benunit, period, ["uc_individual_earned_income_before_mif"], claimants
    )
    with_floor = add_for_members(
        benunit, period, ["uc_individual_earned_income"], claimants
    )
    active = MONTHS_IN_YEAR - suspended
    allowance = benunit("uc_work_allowance", period)
    uplift = parameters(
        period
    ).gov.dwp.universal_credit.standard_allowance.temporary_increase
    base = (maximum_credit - uplift.amount * uplift.months) / MONTHS_IN_YEAR

    def award(earnings, months, uplift_months):
        tapered = p.reduction_rate * max_(0, earnings - allowance)
        monthly = (tapered + unearned_income_reduction) / MONTHS_IN_YEAR
        return uplift_months * max_(0, base + uplift.amount - monthly) + (
            months - uplift_months
        ) * max_(0, base - monthly)

    # Both the suspension and the temporary increase start the tax
    # year in force. In 2021-22 they overlap for April through July.
    overlap = min_(suspended, uplift.months)
    split = award(actual, suspended, overlap) + award(
        with_floor, active, uplift.months - overlap
    )
    # Subtracting the award leaves exactly nil when no month has one.
    # Adding up the monthly reductions could leave a fraction of a penny.
    return where(with_floor > actual, maximum_credit - split, annual)
