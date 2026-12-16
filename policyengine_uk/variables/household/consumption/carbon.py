from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import CARBON_CATEGORIES, emissions_from_spending
from policyengine_uk.utils.supplied_inputs import replaces_definition, stored_as_input
from policyengine_uk.utils.uk_totals import validate_household_weights


def household_spending(household, period):
    """Collect spending before resolving intensities or selecting households."""
    return {category: household(category, period) for category in CARBON_CATEGORIES}


def spending_for_weighted_emissions(household, period, parameters):
    """Collect spending only when the ordinary footprint formula applies."""
    # A reform can abolish a variable without replacing its formula.
    try:
        abolished = parameters(period).gov.abolitions["carbon_consumption"]
    except (AttributeError, KeyError):
        abolished = False

    # An adopted holder can still have the donor's neutralised definition.
    holder = household.get_holder("carbon_consumption")
    if (
        abolished
        or holder.variable.is_neutralized
        or replaces_definition(household, carbon_consumption, period)
    ):
        return None
    return household_spending(household, period)


def weighted_household_emissions(household, period, parameters, weights, spending):
    """Sum footprints across all positive-weight households, including non-shareholders."""
    validate_household_weights(weights)
    include = weights > 0
    if not include.any():
        return np.float64(0)

    # A spending formula may itself have supplied the footprint.
    if spending is None or stored_as_input(household, "carbon_consumption", period):
        footprints = household("carbon_consumption", period)[include]
    else:
        footprints = emissions_from_spending(
            {category: values[include] for category, values in spending.items()},
            parameters,
            period,
        )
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
        spending = household_spending(household, period)
        # A spending formula can supply this very footprint while it is running.
        if stored_as_input(household, "carbon_consumption", period):
            return household.simulation.get_array("carbon_consumption", period)
        return emissions_from_spending(spending, parameters, period)
