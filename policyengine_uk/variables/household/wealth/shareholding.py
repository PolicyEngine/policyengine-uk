from policyengine_uk.model_api import *
from policyengine_uk.utils.household_subset import whole_population_value
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.uk_totals import carried_uk_total, validate_household_weights


class shareholding(Variable):
    label = "Share in the corporate sector"
    documentation = (
        "The household's share of the corporate_sector_wealth of all UK "
        "households, the key that business rates, corporate Stamp Duty Land "
        "Tax, corporate land and the other corporate-incident terms are "
        "allocated by. Where the data carries the UK total "
        "(policyengine_uk.utils.uk_totals), it is the household's "
        "corporate_sector_wealth over that total, whichever households are "
        "simulated. Otherwise, in a simulation built from data, it is over the "
        "simulation's weighted total, so the shares sum to one, and 0 where "
        "that total is 0. Weights used for this total must be finite and "
        "non-negative. A household situation that carries no UK total has "
        "no population to take a share of, so its share is 0 unless set."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(household, period, parameters):
        # A branch holding only some households (utils.household_subset)
        # keeps each household's share in the whole population.
        whole = whole_population_value(household, "shareholding", period)
        if whole is not None:
            return whole
        wealth = household("corporate_sector_wealth", period)
        uk_total = carried_uk_total(household, "corporate_sector_wealth", period)
        carried = uk_total > 0
        share = np.divide(wealth, uk_total, out=np.zeros(len(wealth)), where=carried)
        if carried.all() or not built_from_data(household.simulation):
            return share
        weights = household("household_weight", period)
        validate_household_weights(weights)
        weighted_total = (wealth * weights).sum()
        if weighted_total == 0:
            return share
        return where(carried, share, wealth / weighted_total)
