from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import CARBON_CATEGORIES, emissions_from_spending
from policyengine_uk.utils.supplied_inputs import replaces_definition, stored_as_input
from policyengine_uk.utils.uk_totals import validate_household_weights


def household_spending(household, period, *, include=slice(None)):
    """Collect spending for the selected households before resolving intensities."""
    return {
        category: household(category, period)[include] for category in CARBON_CATEGORIES
    }


def weighted_household_emissions(household, period, parameters, weights):
    """Sum footprints across all households with weight, including non-shareholders.

    The caller reads ``household_weight`` in its own formula and passes it in,
    so the formula that reads beyond its own households is the one listed in
    utils.household_subset.WHOLE_POPULATION_VARIABLES.
    """
    validate_household_weights(weights)

    include = weights > 0
    if not include.any():
        return np.float64(0)

    # A reform can abolish a variable without replacing its formula.
    try:
        abolished = parameters(period).gov.abolitions["carbon_consumption"]
    except (AttributeError, KeyError):
        abolished = False

    # An adopted holder can still have the donor's neutralised definition.
    holder = household.get_holder("carbon_consumption")
    spending = None
    if not (
        abolished
        or holder.variable.is_neutralized
        or replaces_definition(household, carbon_consumption, period)
    ):
        spending = household_spending(household, period, include=include)

    # A spending formula may itself have supplied the footprint.
    if spending is None or stored_as_input(household, "carbon_consumption", period):
        footprints = household("carbon_consumption", period)[include]
    else:
        footprints = emissions_from_spending(spending, parameters, period)
        # As in Core's Holder.put_in_cache for an uncached calculation, record
        # the dependency so a branch override invalidates the tax. The filtered
        # footprints cannot be cached as a result for the whole population.
        holder._record_store(period, next_sequence_number())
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
        return emissions_from_spending(
            household_spending(household, period), parameters, period
        )
