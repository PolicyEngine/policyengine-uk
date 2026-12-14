from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import CARBON_CATEGORIES, emissions_from_spending
from policyengine_uk.utils.supplied_inputs import replaces_definition


def household_emissions(household, period, parameters, *, include=slice(None)):
    """Resolve intensities only for spending in the selected households."""
    spending = {
        category: household(category, period)[include] for category in CARBON_CATEGORIES
    }
    return emissions_from_spending(spending, parameters, period)


def weighted_household_emissions(household, period, parameters, weights):
    """Sum footprints across all households with weight, including non-shareholders.

    The caller reads ``household_weight`` in its own formula and passes it in,
    so the formula that reads beyond its own households is the one listed in
    utils.household_subset.WHOLE_POPULATION_VARIABLES.
    """
    if not np.all(np.isfinite(weights)) or np.any(weights < 0):
        raise ValueError("Household weights must be finite and non-negative")

    include = weights > 0
    if not include.any():
        return np.float64(0)

    # A reform can abolish a variable without replacing its formula.
    try:
        abolished = parameters(period).gov.abolitions["carbon_consumption"]
    except (AttributeError, KeyError):
        abolished = False

    if abolished or replaces_definition(household, carbon_consumption, period):
        footprints = household("carbon_consumption", period)[include]
    else:
        footprints = household_emissions(household, period, parameters, include=include)
        # As in Core's Holder.put_in_cache for an uncached calculation, record
        # the dependency so a branch override invalidates the tax. The filtered
        # footprints cannot be cached as a result for the whole population.
        household.get_holder("carbon_consumption")._record_store(
            period, next_sequence_number()
        )
    return np.multiply(footprints, weights[include], dtype=np.float64).sum()


class carbon_consumption(Variable):
    entity = Household
    label = "Household consumption carbon footprint"
    documentation = (
        "The sum of household spending in each category multiplied by the "
        "corresponding tonnes of carbon dioxide per pound spent."
    )
    unit = "tonne CO2"
    definition_period = YEAR
    value_type = float

    def formula(household, period, parameters):
        return household_emissions(household, period, parameters)
