"""A Scottish home worth exactly a threshold in April 2026 keeps its band (#3572).

Bands I and J of the proposed table take homes worth more than £1 million and
£2 million. A value is compared as it was entered, with the thresholds in the
prices of that year, so no rounding of a projected value moves it.
"""

import math
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk.tests.test_high_value_council_tax_surcharge_additional_home import (
    HOUSE_PRICE_PATHS,
    from_dataset,
    from_situation,
    house_price_reform,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

BAND_D = 2_502.59
# Band I costs 1,039 and band J 1,666 for each 360 of band D.
ADDITION = {
    None: 0,
    "I": BAND_D * (1_039 / 360 - 1),
    "J": BAND_D * (1_666 / 360 - 1),
}
# The home pays band D now.
BAND_BY_2026_VALUE = {
    999_999.99: None,
    1_000_000: None,
    1_000_000.01: "I",
    1_999_999.99: "I",
    2_000_000: "I",
    2_000_000.01: "J",
}


@pytest.mark.parametrize(
    "path", list(HOUSE_PRICE_PATHS.values()), ids=HOUSE_PRICE_PATHS
)
@pytest.mark.parametrize("build", [from_situation, from_dataset])
def test_a_home_worth_exactly_a_threshold_keeps_its_band(build, path):
    n = len(BAND_BY_2026_VALUE)
    simulation = build(
        {
            "region": ["SCOTLAND"] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax_band": ["D"] * n,
            "main_residence_value": [float(value) for value in BAND_BY_2026_VALUE],
        },
        reform={
            "gov.contrib.scotland.high_value_council_tax.in_effect": {
                "2028-01-01.2100-12-31": True
            },
            **(house_price_reform(path) or {}),
        },
    )
    expected = [ADDITION[band] for band in BAND_BY_2026_VALUE.values()]
    for year in range(2028, 2046):
        simulation.set_input("council_tax_band_d_amount", year, np.full(n, BAND_D))
        simulation.set_input("simulated_council_tax", year, np.full(n, BAND_D))
        np.testing.assert_allclose(
            simulation.calculate("scottish_high_value_council_tax", year),
            expected,
            rtol=0,
            atol=0.01,
            err_msg=str(year),
        )


@pytest.mark.parametrize("build", [from_situation, from_dataset])
@pytest.mark.parametrize("threshold, band", [(1_000_000, None), (2_000_000, "I")])
def test_a_home_entered_in_the_prices_of_2024(build, threshold, band):
    # The model's own index: 1.19476 in 2024 and 1.25193 in 2026. The two ways
    # of writing the same limit differ in the last binary digit.
    exact = float(Fraction(threshold) * Fraction("1.19476") / Fraction("1.25193"))
    product = threshold * (1.19476 / 1.25193)
    penny_above = math.floor(exact * 100 + 1) / 100
    values = [exact - 0.01, exact, product, penny_above]
    n = len(values)
    simulation = build(
        {
            "region": ["SCOTLAND"] * n,
            "tenure_type": ["OWNED_OUTRIGHT"] * n,
            "council_tax_band": ["D"] * n,
            "main_residence_value": values,
        },
        reform={
            "gov.contrib.scotland.high_value_council_tax.in_effect": {
                "2028-01-01.2100-12-31": True
            }
        },
        year=2024,
    )
    above = {None: "I", "I": "J"}[band]
    expected = [ADDITION[band]] * 3 + [ADDITION[above]]
    for year in range(2028, 2046):
        simulation.set_input("council_tax_band_d_amount", year, np.full(n, BAND_D))
        simulation.set_input("simulated_council_tax", year, np.full(n, BAND_D))
        np.testing.assert_allclose(
            simulation.calculate("scottish_high_value_council_tax", year),
            expected,
            rtol=0,
            atol=0.01,
            err_msg=str(year),
        )
