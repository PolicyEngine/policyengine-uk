"""Universal Credit during the coronavirus minimum income floor suspension."""

import numpy as np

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
