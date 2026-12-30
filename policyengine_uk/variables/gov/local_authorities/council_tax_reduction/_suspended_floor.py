from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    award_and_student_income,
    awards_by_period,
)


def add_suspended_floor_months(
    benunit, period, parameters, reduction, maximum_reduction, withdrawal_rate, in_area
):
    """The year's reduction for a family with an award of Universal Credit
    only while the minimum income floor is suspended.

    ``reduction`` is the reduction for a whole year without an award. It
    stands for the months when the floor applies again. In the suspended
    months councils use the Secretary of State's figures for the award:
    earnings without the floor, unearned income and the award itself, less
    the maximum amount (WSI 2013/3029 Sch 6 paras 3 and 9; Default Scheme,
    SI 2012/2886 Sch para 37). ``maximum_reduction`` is the year's
    reduction before any excess income. Other families keep ``reduction``.
    """
    universal_credit = parameters(period).gov.dwp.universal_credit
    months = universal_credit.means_test.minimum_income_floor.suspended_months
    if not 0 < months < MONTHS_IN_YEAR:
        return reduction
    share = months / MONTHS_IN_YEAR
    claimants = benunit.members("is_uc_assessed_claimant", period)
    earnings = add_for_members(
        benunit, period, ["uc_individual_earned_income_before_mif"], claimants
    )
    # The year's award, after the benefit cap and before debt deductions,
    # counts in the suspended months, though the temporary increase alone can
    # carry a small award on to September. That increase and the suspension
    # both start with the tax year.
    award = benunit("universal_credit", period) + benunit("uc_deductions", period)
    uplift = universal_credit.standard_allowance.temporary_increase
    maximum_award = share * (
        benunit("uc_maximum_amount", period) - uplift.amount * uplift.months
    ) + uplift.amount * min_(months, uplift.months)
    income = share * (earnings + benunit("uc_unearned_income", period))
    monthly = awards_by_period(benunit, period, parameters)
    if monthly is not None:
        known, _ = monthly
        _, student = award_and_student_income(benunit, period, parameters)
        # Replace the annual average with the student income in these months.
        difference = student[: int(months)].sum(axis=0) - share * student.sum(axis=0)
        income = where(known, income + difference, income)
    excess_income = max_(
        0,
        income + award - maximum_award,
    )
    suspended = max_(0, share * maximum_reduction - withdrawal_rate * excess_income)
    claims = benunit("council_tax_reduction_claimant_benunit", period) & benunit(
        "would_claim_council_tax_reduction", period
    )
    return where(
        in_area
        & benunit("council_tax_reduction_uc_award_only_in_suspended_months", period),
        (1 - share) * reduction + claims * suspended,
        reduction,
    )
