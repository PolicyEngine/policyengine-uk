"""Universal Credit during the coronavirus minimum income floor suspension."""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR

from policyengine_uk.utils.single_precision import exact_amount
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def suspended_months(parameters, period):
    uc = parameters(period).gov.dwp.universal_credit
    return uc.means_test.minimum_income_floor.suspended_months


def suspended_earnings(person, period):
    """Remove only the amount the model added for the floor."""
    name = "uc_individual_earned_income"
    earnings = person(name, period)
    if is_supplied_input(person, name, period, earnings):
        return earnings
    actual = person("uc_individual_earned_income_before_mif", period)
    return np.where(
        person("uc_mif_applies", period), np.minimum(actual, earnings), earnings
    )


def claimant_earnings(benunit, period):
    claimants = benunit.members("is_uc_assessed_claimant", period)
    return benunit.sum(suspended_earnings(benunit.members, period) * claimants)


def suspension_award(benunit, period, parameters):
    """Annual pre-cap award and number of payable periods, starting in April.

    The floor can only increase earnings and the temporary increase expires,
    so all payable months precede the first nil month at the annual taper.
    """
    uc = parameters(period).gov.dwp.universal_credit
    uplift = uc.standard_allowance.temporary_increase
    suspended = suspended_months(parameters, period)
    maximum = exact_amount(benunit("uc_maximum_amount", period))
    base = maximum - uplift.amount * uplift.months
    unearned = exact_amount(benunit("uc_unearned_income", period))
    earned = benunit("uc_earned_income", period)
    before = after = exact_amount(earned)
    if suspended < MONTHS_IN_YEAR and not is_supplied_input(
        benunit, "uc_earned_income", period, earned
    ):
        actual = claimant_earnings(benunit, period)
        person = benunit.members
        floor = benunit.sum(
            person("uc_individual_earned_income", period)
            * person("is_uc_assessed_claimant", period)
        )
        allowance = exact_amount(benunit("uc_work_allowance", period))
        before = np.where(
            floor > actual, np.maximum(0, exact_amount(actual) - allowance), before
        )
        after = np.where(
            floor > actual, np.maximum(0, exact_amount(floor) - allowance), after
        )

    def part(earnings, months, increase):
        reduction = uc.means_test.reduction_rate * earnings + unearned
        monthly = (base - reduction) / MONTHS_IN_YEAR + increase
        # SI 2013/376 reg 6(1): half a penny rounds up. Discard binary
        # arithmetic noise at a half-penny before taking the whole pence.
        pence = np.maximum(0, np.floor(np.round(monthly * 100, 8) + 0.5))
        return months * pence, months * (pence > 0)

    overlap = min(suspended, uplift.months)
    parts = (
        part(before, overlap, uplift.amount),
        part(before, suspended - overlap, 0),
        part(after, uplift.months - overlap, uplift.amount),
        part(after, MONTHS_IN_YEAR - max(suspended, uplift.months), 0),
    )
    return sum(amount for amount, _ in parts) / 100, sum(count for _, count in parts)
