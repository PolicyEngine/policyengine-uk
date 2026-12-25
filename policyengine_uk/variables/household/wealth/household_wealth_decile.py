from itertools import accumulate

from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import whole_population_value
from policyengine_uk.utils.stochastic import splitmix64_uniform

# Salts 0 to 3 of splitmix64_uniform belong to draws on benefit unit, household
# and person identifiers, which can hold the same numbers as household_id. A
# salt of its own keeps the order of tied households independent of those draws.
WEALTH_TIE_SALT = 4


def deciles_in_order(weights, sizes):
    """The decile of each household, for households already in rank order.

    A household's decile is where its cumulative share of people ends. The
    shares are added and compared as whole numbers, with no rounding, so a
    share that ends exactly on a decile's edge stays in that decile.
    """
    weights = np.asarray(weights, dtype=np.float64)
    if not np.isfinite(weights).all():
        raise ValueError("Cannot rank households by wealth: a weight is not finite.")
    # Every weight is a whole number of up to 53 bits times a power of two.
    # Counting in the smallest of those powers makes every weight whole.
    fraction, exponent = np.frexp(weights)
    whole = np.ldexp(fraction, 53).astype(np.int64)
    shift = exponent - exponent.min(initial=0)
    people = [
        (number * size) << places
        for number, size, places in zip(
            whole.tolist(), np.asarray(sizes, dtype=np.int64).tolist(), shift.tolist()
        )
    ]
    total = sum(people)
    if total == 0:
        raise ZeroDivisionError(
            "Cannot rank households by wealth with zero total weight."
        )
    # Minus the floor of the negative is the ceiling. A zero-weight household
    # at the start of the order would get 0.
    return [min(max(-(-10 * ending // total), 1), 10) for ending in accumulate(people)]


class household_wealth_decile(Variable):
    label = "household wealth decile"
    documentation = (
        "Person-weighted decile of gross total_wealth, before debt deductions. "
        "Each household's weight is household_weight * household_count_people. "
        "Equal wealth values are ranked by a fixed hash of household_id, so "
        "that tied households are not placed in id order. The hash has a salt "
        "of its own, so the order does not follow any of the model's draws. "
        "The order of the rows does not affect the result where each household "
        "has its own household_id. Households with no id, or the same id, are "
        "ranked in row order. Negative total_wealth participates in the "
        "ranking before its output is set to -1. Every other household gets a "
        "decile from 1 to 10, also one with zero weight. The ranking raises an "
        "error if the weights add up to zero or one of them is not finite. "
        "Household weights are indivisible, so decile bins can still be empty."
    )
    entity = Household
    definition_period = YEAR
    value_type = int

    def formula(household, period, parameters):
        # A branch holding only some households (utils.household_subset)
        # keeps each household's place in the whole population.
        whole = whole_population_value(household, "household_wealth_decile", period)
        if whole is not None:
            return whole
        wealth = household("total_wealth", period)
        count_people = household("household_count_people", period)
        household_weight = household("household_weight", period)
        household_id = household("household_id", period)
        tie_key = splitmix64_uniform(household_id, salt=WEALTH_TIE_SALT)
        # Split equal wealth by the fixed hash, not by id order, without
        # changing wealth. Two ids can share a hash, so the id comes next.
        # np.lexsort sorts by its last key first.
        order = np.lexsort((household_id, tie_key, wealth))
        # Rank in that order, then put the deciles back in the rows' order.
        decile = np.empty(len(wealth))
        decile[order] = deciles_in_order(household_weight[order], count_people[order])
        # Set negatives to -1.
        # This avoids the bottom decile summing to a negative number,
        # which would flip the % change in the interface.
        return where(wealth < 0, -1, decile)
