"""WSI 2013/3029 Schedules 6, 7 and 11, paragraph 4 of Schedule 11."""

import numpy as np

from policyengine_uk.model_api import MONTHS_IN_YEAR
from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.uc_suspension import claimant_earnings, suspended_months
from policyengine_uk.variables.gov.dwp.universal_credit._assessment_periods import (
    award_and_student_income,
    supplied,
)
from policyengine_uk.variables.gov.dwp.universal_credit.deductions._reduction_allocation import (
    uc_reductions_by_period,
)


def welsh_grant_reduction(
    benunit, period, parameters, eligible, annual, maximum, rate, income, amount
):
    """Apply the taper and zero floor separately in each assessment period."""
    person = benunit.members
    grant = person("student_grant_counted_for_benefits", period)
    if not (grant > 0).any():
        return annual
    claimant = person("is_uc_assessed_claimant", period)
    periods = np.clip(
        person("uc_student_income_assessment_periods", period), 0, MONTHS_IN_YEAR
    )
    eligible = eligible & benunit.any(
        (grant > 0)
        & claimant
        & (periods > 0)
        & (person("uc_student_income", period) > 0)
    )
    if not eligible.any():
        return annual
    has_uc = benunit("council_tax_reduction_working_age_has_universal_credit", period)
    eligible &= has_uc & ~benunit(
        "council_tax_reduction_working_age_passported", period
    )
    if not eligible.any() or supplied(benunit, period, ["universal_credit"]):
        return annual
    split = uc_reductions_by_period(benunit, period, parameters)
    if split is None:
        return annual
    known, awards, _, cap = split
    before, student = award_and_student_income(benunit, period, parameters)
    ended = (before > 0) & (awards == 0) & (student > 0)
    eligible &= known & ended.any(axis=0)
    if not eligible.any():
        return annual

    # Reuse the scheme's net earnings, disregards, childcare and premiums
    # without UC. Changing just the grant would leave the UC maximum in place.
    with benunit.simulation.temporary_branch("welsh_grant_without_uc") as branch:
        branch.set_input(
            "council_tax_reduction_working_age_has_universal_credit",
            period,
            has_uc & ~eligible,
        )
        family = branch.populations["benunit"]
        own_income = exact_amount(
            family("council_tax_reduction_working_age_applicable_income", period)
        )
        own_amount = exact_amount(
            family("council_tax_reduction_working_age_applicable_amount", period)
        )

    # The entry already excludes Sch 11 para 4(2) and (4). The expenses in
    # para 4(3) have the same annual amounts as ESA. Each period represents
    # 52/12 weeks, so the weeks cancel when allocating the net grant.
    rules = parameters(period).gov.dwp.ESA.income.student_income
    loan = exact_amount(person("student_loan_counted_for_benefits", period))
    no_loan = ~benunit.any(claimant & (loan > 0))
    expenses = (rules.travel + rules.books_and_equipment) * benunit.project(no_loan)
    divisor = np.maximum(1, periods)
    monthly = np.maximum(0, exact_amount(grant) - expenses) / divisor
    # Keep the existing UC treatment of loan income alone.
    disregard = parameters(
        period
    ).gov.dwp.universal_credit.means_test.student_income_disregard
    loan_pence = (np.rint(loan * 100) + divisor // 2) // divisor
    monthly += np.maximum(0, loan_pence / 100 - disregard)
    support = np.stack(
        [benunit.sum(monthly * claimant * (periods > i)) for i in range(MONTHS_IN_YEAR)]
    )
    own_excess = (own_income - own_amount) / MONTHS_IN_YEAR + support
    # Remove only the varying parts of the Secretary of State's annual
    # figure, then put them back in the periods to which they belong.
    award = awards - cap
    fixed = income - amount - student.sum(axis=0) - award.sum(axis=0)
    uc_excess = fixed / MONTHS_IN_YEAR + student + award
    # In 2021-22 the UC uplift and the suspension of the income floor
    # ended in different months. Use the same timing as the UC calculation.
    suspended = suspended_months(parameters, period)
    if 0 < suspended < MONTHS_IN_YEAR:
        month = np.arange(MONTHS_IN_YEAR)[:, None]
        uplift = parameters(
            period
        ).gov.dwp.universal_credit.standard_allowance.temporary_increase
        uc_excess += uplift.amount * (
            uplift.months / MONTHS_IN_YEAR - (month < uplift.months)
        )
        earnings = benunit("council_tax_reduction_working_age_earned_income", period)
        uc_excess += (
            (month < suspended)
            * (claimant_earnings(benunit, period) - earnings)
            / MONTHS_IN_YEAR
        )
    excess = np.where(awards > 0, uc_excess, own_excess)
    reduction = np.maximum(0, maximum / MONTHS_IN_YEAR - rate * np.maximum(0, excess))
    return np.where(eligible, reduction.sum(axis=0), annual)
