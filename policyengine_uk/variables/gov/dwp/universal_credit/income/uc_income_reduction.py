from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.uc_september import (
    APRIL_TO_AUGUST,
    PERIODS,
    period_total,
    september_parts,
    weighted_amount,
)
from policyengine_uk.utils.uc_suspension import suspended_months
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    award_before_student_income,
    counted_student_income,
    disabled_child_adjustment,
    element_adjustment,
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
        p = parameters(period).gov.dwp.universal_credit.means_test

        def annual(group, known_maximum=None):
            earned = p.reduction_rate * group("uc_earned_income", period)
            total = earned + group("uc_unearned_income", period)
            maximum = known_maximum
            if maximum is None:
                maximum = group("uc_maximum_amount", period)
            taken = min_(maximum, total)
            adjustment = element_adjustment(group, period, parameters)
            if adjustment is not None:
                # Reg 22 floors the award before adding the months. Use
                # the ordinary calculation where the floor never binds.
                difference = maximum.astype(float) + adjustment - total
                straddles = (difference.min(axis=0) < 0) & (difference.max(axis=0) > 0)
                # On one side of September the additions of its own months
                # can differ from the year's mean in the maximum.
                own = period_total(group, period, adjustment)
                straddles |= (np.abs(own) > MONTHS_IN_YEAR * HALF_PENNY) & (total > 0)
                # The cap and the debts of a family whose addition covers
                # some months need an award that is the sum of its months,
                # each with its deduction in whole pennies (reg 6).
                disability = disabled_child_adjustment(group, period, parameters)
                if disability is not None:
                    varies = (np.abs(disability) > HALF_PENNY).any(axis=0)
                    straddles |= varies & (total > 0)
                if straddles.any():
                    awards = monthly_award_before_student_income(
                        group, period, parameters
                    )
                    remaining = period_total(group, period, awards)
                    taken = where(straddles, maximum - remaining, taken)
            if known_maximum is not None:
                return taken
            return np.stack([taken, maximum])

        # Apply the annual floor separately on each side. Where monthly
        # awards are known, sum them before subtracting from the maximum
        # so two separately stored reductions cannot lose another penny.
        parts = september_parts(benunit, period, annual)
        maximum_credit = benunit("uc_maximum_amount", period)
        if parts is None:
            reduction = annual(benunit, maximum_credit)
        else:
            # A student can lose eligibility in September. The annual
            # maximum still includes the standard allowance, so recover
            # the award from the maximum and reduction in each part.
            taken, maximum = weighted_amount(*parts)
            # When both maxima include the allowance, the two expressions
            # are equivalent. Keep the original precision in those cases.
            loses_award = (parts[0][1] > 0) & (parts[1][1] == 0)
            reduction = where(loses_award, maximum_credit - (maximum - taken), taken)
            nothing_left = np.all([part[0] == part[1] for part in parts], axis=0)
            # A fraction of a penny in every month can still passport a
            # family to Scottish benefits. Check the rounded deductions
            # only for crossings below half a penny per month on both sides.
            threshold = MONTHS_IN_YEAR * HALF_PENNY
            small = np.all([part[1] - part[0] < threshold for part in parts], axis=0)
            check = small & ~nothing_left
            if check.any():
                crossing = benunit.any(
                    benunit.members(PERIODS, period) == APRIL_TO_AUGUST
                )
                before = award_before_student_income(benunit, period, parameters)
                nothing_left |= check & crossing & (before == 0)
            reduction = where(nothing_left, maximum_credit, reduction)
        student_income = benunit.sum(
            counted_student_income(benunit, period, parameters)
        )
        # In 2021-22 the temporary increase and the suspension of the minimum
        # income floor ended within the year, so an award can last for some
        # assessment periods only. It is their sum, as for families with student
        # income. Every other family keeps the annual calculation, including
        # those in a mixed simulation.
        changes = 0 < suspended_months(parameters, period) < MONTHS_IN_YEAR
        if not changes and not (student_income > 0).any():
            return reduction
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
        return where(changes | (student_income > 0), by_period, reduction)
