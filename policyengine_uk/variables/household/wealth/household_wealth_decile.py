from policyengine_uk.model_api import *
from policyengine_uk.utils.stochastic import splitmix64_uniform

# Salts 0 to 3 of splitmix64_uniform belong to draws on benefit unit, household
# and person identifiers, which can hold the same numbers as household_id. A
# salt of its own keeps the order of tied households independent of those draws.
WEALTH_TIE_SALT = 4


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
        "ranking before its output is set to -1. With finite weights, every "
        "other household gets a decile from 1 to 10, also one with zero "
        "weight, but the ranking raises an error if every household has zero "
        "weight. "
        "Household weights are indivisible, so decile bins can still be empty."
    )
    entity = Household
    definition_period = YEAR
    value_type = int

    def formula(household, period, parameters):
        wealth = household("total_wealth", period)
        count_people = household("household_count_people", period)
        household_weight = household("household_weight", period)
        household_id = household("household_id", period)
        tie_key = splitmix64_uniform(household_id, salt=WEALTH_TIE_SALT)
        # Split equal wealth by the fixed hash, not by id order, without
        # changing wealth. Two ids can share a hash, so the id comes next.
        # np.lexsort sorts by its last key first.
        order = np.lexsort((household_id, tie_key, wealth))
        # Rank in that order, so the weights add up the same way whatever the
        # order of the rows, then put the deciles back in the rows' order.
        ranked = MicroSeries(
            np.arange(len(wealth)), weights=(household_weight * count_people)[order]
        )
        decile = np.empty(len(wealth))
        # A zero-weight household at the start of the order would get 0.
        decile[order] = np.clip(ranked.decile_rank().values, 1, 10)
        # Set negatives to -1.
        # This avoids the bottom decile summing to a negative number,
        # which would flip the % change in the interface.
        return where(wealth < 0, -1, decile)
