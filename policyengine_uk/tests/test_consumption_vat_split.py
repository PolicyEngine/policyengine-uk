"""Check how the VAT bases use household expenditure."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


YEAR = 2026
SPENDING_CATEGORIES = (
    "food_and_non_alcoholic_beverages",
    "alcohol_and_tobacco",
    "clothing_and_footwear",
    "housing_water_and_electricity",
    "household_furnishings",
    "health",
    "transport",
    "communication",
    "recreation",
    "education",
    "restaurants_and_hotels",
    "miscellaneous",
)


def test_each_spending_category_feeds_the_aggregate_vat_bases():
    # Each household spends in just one category.
    simulation = Simulation(
        situation={
            "people": {
                category: {"age": {YEAR: 40}} for category in SPENDING_CATEGORIES
            },
            "benunits": {
                category: {"members": [category]} for category in SPENDING_CATEGORIES
            },
            "households": {
                category: {
                    "members": [category],
                    f"{category}_consumption": {YEAR: 1_000},
                    "full_rate_vat_expenditure_rate": {YEAR: 0.6},
                }
                for category in SPENDING_CATEGORIES
            },
        },
        # Use synthetic shares to exercise a positive non-energy reduced-rate base.
        reform={
            "gov.hmrc.vat.reduced_rate_share": {YEAR: 0.04},
            "gov.hmrc.vat.domestic_fuel_and_power_share": {YEAR: 0.01},
        },
    )

    total = simulation.calculate("consumption", YEAR)
    standard_rated = simulation.calculate("full_rate_vat_consumption", YEAR)
    reduced_rated = simulation.calculate("reduced_rate_vat_consumption", YEAR)
    for category, spending, standard, reduced in zip(
        SPENDING_CATEGORIES, total, standard_rated, reduced_rated, strict=True
    ):
        assert spending == 1_000, category
        assert standard == 600, category
        assert reduced == pytest.approx(30), category


def test_food_spending_metadata_names_non_alcoholic_beverages():
    variable = system.variables["food_and_non_alcoholic_beverages_consumption"]

    assert variable.label == "Food and non-alcoholic beverage consumption"
    assert "non-alcoholic beverages" in variable.documentation
