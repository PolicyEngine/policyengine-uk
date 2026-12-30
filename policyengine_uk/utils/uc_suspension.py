"""Universal Credit during the coronavirus minimum income floor suspension."""

import numpy as np

from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def suspended_months(parameters, period):
    uc = parameters(period).gov.dwp.universal_credit
    return uc.means_test.minimum_income_floor.suspended_months


def earnings_with_floor(person, period, actual):
    """Reg. 62(2)-(3), including the limit on a couple's combined income."""
    claimant = person("is_uc_assessed_claimant", period)
    own = actual * claimant
    partner = person.benunit.sum(own) - own
    threshold = person("uc_minimum_income_floor", period)
    combined = person.benunit.sum(threshold * claimant)
    floor = threshold - np.maximum(0, threshold + partner - combined)
    applies = (
        person("uc_mif_applies", period)
        & claimant
        & (actual < threshold)
        & (actual + partner < combined)
    )
    return np.where(applies, floor, actual)


def suspended_earnings(person, period):
    """Remove a binding floor, including one entered alongside the trade."""
    name = "uc_individual_earned_income"
    earnings = person(name, period)
    actual = person("uc_individual_earned_income_before_mif", period)
    if is_supplied_input(person, name, period, earnings):
        modelled = earnings_with_floor(person, period, actual)
        matches = (
            (person("self_employment_income", period) != 0)
            & (modelled > actual)
            & (whole_pence(earnings) == whole_pence(modelled))
        )
        return np.where(matches, actual, earnings)
    return np.where(
        person("uc_mif_applies", period), np.minimum(actual, earnings), earnings
    )


def claimant_earnings(benunit, period):
    claimants = benunit.members("is_uc_assessed_claimant", period)
    return benunit.sum(suspended_earnings(benunit.members, period) * claimants)
