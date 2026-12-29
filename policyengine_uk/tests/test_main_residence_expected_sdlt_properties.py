"""Annualised SDLT on the main home, independent of the purchase draw.

The two pure buyer types must match the realised charge exactly. For a
mixture, allow four float32 ulps at the upper bound for rounding the share
complement, the weighted charges, their sum and the probability scaling.
Prices retain their float64 precision through the relief limit comparison.
"""

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.simulations import SimulationBuilder

from policyengine_uk.system import system

PROPERTY_SETTINGS = settings(max_examples=6, deadline=None, derandomize=True)
YEARS = st.sampled_from([2024, 2025, 2026, 2027])
PRICE = st.integers(0, 500_000_000).map(lambda pence: pence / 100)
RATE = st.floats(0, 1, width=32)
# Both the temporary and ordinary main-home bands and relief limits.
EDGES = [125_000, 250_000, 300_000, 425_000, 500_000, 625_000, 925_000, 1_500_000]


def simulate(year, inputs):
    """Build a fresh situation for each example using the same baseline rules."""
    builder = SimulationBuilder()
    builder.set_default_period(year)
    return builder.build_from_dict(system, inputs)


@PROPERTY_SETTINGS
@example(2014, 250_000.01)
@example(2024, 625_000.01)
@example(2026, 500_000.01)
@given(YEARS, PRICE)
def test_certain_purchase_matches_residential_sdlt(year, price):
    # At each price, compare repeat buyers and first-time buyers with the
    # matching purchase draw. No household buys an additional dwelling.
    prices = EDGES + [price]
    n = len(prices)
    sim = simulate(
        year,
        {
            "main_residence_value": prices * 2,
            "region": ["LONDON"] * (2 * n),
            "property_purchased": [True] * (2 * n),
            "main_residential_property_purchased_is_first_home": [False] * n
            + [True] * n,
            "main_residence_purchase_probability": [1] * (2 * n),
            "main_residence_first_purchase_share": [0] * n + [1] * n,
        },
    )
    np.testing.assert_array_equal(
        sim.calculate("annualised_main_residence_sdlt", year),
        sim.calculate("sdlt_on_residential_property_transactions", year),
    )
    first = sim.calculate("main_residence_sdlt_if_first_purchase", year)
    other = sim.calculate("main_residence_sdlt_if_other_purchase", year)
    assert np.all(first <= other)


@PROPERTY_SETTINGS
@example(2026, 400_000, 0.13, 0.37)
@example(2024, 625_000, 0, 0.5)
@given(YEARS, PRICE, RATE, RATE)
def test_annualised_sdlt_is_linear_and_bounded(year, price, probability, share):
    # Two identical homes with the same buyer mix, one certain to be bought.
    sim = simulate(
        year,
        {
            "main_residence_value": [price, price],
            "region": ["NORTHERN_IRELAND"] * 2,
            "main_residence_purchase_probability": [1, probability],
            "main_residence_first_purchase_share": [share, share],
        },
    )
    certain, weighted = map(
        float, sim.calculate("annualised_main_residence_sdlt", year)
    )
    p = float(sim.calculate("main_residence_purchase_probability", year)[1])
    first = float(sim.calculate("main_residence_sdlt_if_first_purchase", year)[1])
    other = float(sim.calculate("main_residence_sdlt_if_other_purchase", year)[1])
    upper = p * max(first, other)
    tolerance = 4 * float(np.spacing(np.float32(upper)))
    assert abs(weighted - p * certain) <= tolerance
    assert 0 <= weighted <= upper + tolerance
