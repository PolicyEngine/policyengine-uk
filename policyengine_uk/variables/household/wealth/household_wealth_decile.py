from policyengine_uk.model_api import *
from policyengine_uk.utils.stochastic import splitmix64_uniform


class household_wealth_decile(Variable):
    label = "household wealth decile"
    documentation = (
        "Person-weighted decile of gross total_wealth, before debt deductions. "
        "Each household's weight is household_weight * household_count_people. "
        "Equal wealth values are ranked by a fixed hash of household_id, so "
        "that tied households are not placed in id order, and then by row "
        "order. A simulation built from data holds its households in "
        "household_id order, so the order of the dataset's rows does not "
        "affect the result. Where the formula is called directly, shuffling "
        "the rows leaves each household's decile the same up to float "
        "rounding of the weight total. Negative total_wealth participates in "
        "the ranking before its output is set to -1. Every other household "
        "gets a decile from 1 to 10, also one with zero weight, but the "
        "ranking raises an error if every household has zero weight. "
        "Household weights are indivisible, so decile bins can still be empty."
    )
    entity = Household
    definition_period = YEAR
    value_type = int

    def formula(household, period, parameters):
        wealth = household("total_wealth", period)
        count_people = household("household_count_people", period)
        household_weight = household("household_weight", period)
        tie_key = splitmix64_uniform(household("household_id", period), salt=0)
        # Split equal wealth by the fixed hash, not by id order, without
        # changing wealth. np.lexsort sorts by its last key first.
        order = np.lexsort((np.arange(len(wealth)), tie_key, wealth))
        wealth_rank = np.empty(len(wealth), dtype=int)
        wealth_rank[order] = np.arange(len(wealth))
        weighted_wealth = MicroSeries(
            wealth_rank, weights=household_weight * count_people
        )
        # A zero-weight household at the start of the order would get 0.
        decile = np.clip(weighted_wealth.decile_rank().values, 1, 10)
        # Set negatives to -1.
        # This avoids the bottom decile summing to a negative number,
        # which would flip the % change in the interface.
        return where(wealth < 0, -1, decile)
