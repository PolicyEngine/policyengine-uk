"""Earnings in a year in which the minimum income floor is partly suspended."""

from policyengine_core.model_api import max_, where

from policyengine_uk.model_api import MONTHS_IN_YEAR


def person_earnings_in_floor_suspension(person, period, parameters):
    """Each person's earnings over the periods that have an award.

    The floor's extra earnings count for the share of the year it applies,
    and not at all where it leaves no award: Council Tax Reduction then
    follows the actual earnings.
    """
    with_floor = person("uc_individual_earned_income", period)
    p = parameters(period).gov.dwp.universal_credit.means_test
    suspended = p.minimum_income_floor.suspended_months
    if not 0 < suspended < MONTHS_IN_YEAR:
        return with_floor
    actual = person("uc_individual_earned_income_before_mif", period)
    benunit = person.benunit
    claimant = person("is_uc_assessed_claimant", period)
    floor = person("uc_mif_applies", period) & (with_floor > actual)
    earnings = benunit.sum(with_floor * claimant)
    reduction = p.reduction_rate * max_(
        0, earnings - benunit("uc_work_allowance", period)
    ) + benunit("uc_unearned_income", period)
    award = reduction < benunit("uc_maximum_amount", period)
    share = award * (1 - suspended / MONTHS_IN_YEAR)
    return where(floor, actual + (with_floor - actual) * share, with_floor)
