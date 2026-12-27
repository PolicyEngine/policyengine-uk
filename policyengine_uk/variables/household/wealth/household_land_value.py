from policyengine_uk.model_api import *
import numpy as np


class household_land_value(Variable):
    entity = Household
    label = "Land value"
    documentation = (
        "Estimated UK land value: main_residence_land_value replaces the "
        "regional estimate for the main home only when "
        "main_residence_land_value_supplied is true. The regional intensity "
        "still applies to other residential, non-residential and unclassified "
        "other property. Without a supplied main-home value, the regional "
        "estimate applies to all those property components. Direct UK land "
        "counts at full value; identified overseas holdings are excluded."
    )
    unit = GBP
    definition_period = YEAR
    value_type = float
    quantity_type = STOCK

    def formula(household, period, parameters):
        region = household("region", period)
        Region = region.possible_values
        domestic_property = add(
            household,
            period,
            [
                "residential_property_value",
                "non_residential_property_value",
                "other_property_value",
            ],
        )
        owned_land = household("owned_land", period)

        regional = parameters(
            period
        ).household.wealth.land.intensity.property_wealth_by_region

        property_wealth_intensity = np.select(
            [
                region == Region.LONDON,
                region == Region.SOUTH_EAST,
                region == Region.EAST_OF_ENGLAND,
                region == Region.SOUTH_WEST,
                region == Region.WEST_MIDLANDS,
                region == Region.EAST_MIDLANDS,
                region == Region.NORTH_WEST,
                region == Region.YORKSHIRE,
                region == Region.SCOTLAND,
                region == Region.WALES,
                region == Region.NORTH_EAST,
                region == Region.NORTHERN_IRELAND,
            ],
            [
                regional.LONDON,
                regional.SOUTH_EAST,
                regional.EAST_OF_ENGLAND,
                regional.SOUTH_WEST,
                regional.WEST_MIDLANDS,
                regional.EAST_MIDLANDS,
                regional.NORTH_WEST,
                regional.YORKSHIRE,
                regional.SCOTLAND,
                regional.WALES,
                regional.NORTH_EAST,
                regional.NORTHERN_IRELAND,
            ],
            default=regional.UNKNOWN,
        )

        main_home_land = household("main_residence_land_value", period)
        main_home_land_supplied = household(
            "main_residence_land_value_supplied", period
        )
        other_property = add(
            household,
            period,
            [
                "other_residential_property_value",
                "non_residential_property_value",
                "other_property_value",
            ],
        )
        # Retain the existing fallback, including a supplied residential total.
        # The supplied path reads components directly, avoiding subtraction of
        # the home from an aggregate and its possible precision loss.
        return (
            where(
                main_home_land_supplied,
                main_home_land + other_property * property_wealth_intensity,
                domestic_property * property_wealth_intensity,
            )
            + owned_land
        )
