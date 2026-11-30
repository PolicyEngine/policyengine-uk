"""Carbon intensities of household spending."""

# The spending categories consumption adds, in the order carbon_consumption
# sums them.
CARBON_CATEGORIES = [
    "food_and_non_alcoholic_beverages_consumption",
    "alcohol_and_tobacco_consumption",
    "clothing_and_footwear_consumption",
    "housing_water_and_electricity_consumption",
    "household_furnishings_consumption",
    "health_consumption",
    "transport_consumption",
    "communication_consumption",
    "recreation_consumption",
    "education_consumption",
    "restaurants_and_hotels_consumption",
    "miscellaneous_consumption",
]


def carbon_intensities(parameters, period) -> list:
    """Use aggregate emissions per pound when available and sector intensities otherwise."""
    consumption = parameters(period).household.consumption
    aggregate_spending = consumption.total_by_category
    carbon = consumption.carbon
    aggregate_emissions = carbon.emissions

    intensities = []
    for category in CARBON_CATEGORIES:
        sector = category.removesuffix("_consumption")
        spending = aggregate_spending[category] if category in aggregate_spending else 0
        if spending > 0 and sector in aggregate_emissions:
            intensities.append(aggregate_emissions[sector] / spending)
        else:
            intensities.append(carbon.intensity[category])
    return intensities


def published_emissions(parameters, period) -> float:
    """The published emissions of all of CARBON_CATEGORIES' sectors."""
    carbon = parameters(period).household.consumption.carbon
    return sum(
        carbon.emissions[category.replace("_consumption", "")]
        for category in CARBON_CATEGORIES
    )
