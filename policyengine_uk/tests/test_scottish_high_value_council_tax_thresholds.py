"""A Scottish home worth exactly a threshold in April 2026 keeps its band (#3572).

Bands I and J of the proposed table take homes worth more than £1 million and
£2 million. The value grows with house prices, in two steps for a dataset, and
the thresholds have to take the same steps.
"""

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
    p = simulation.tax_benefit_system.parameters(
        "2028-04-01"
    ).gov.contrib.scotland.high_value_council_tax
    ratio = {None: 1, "I": p.band_i_ratio, "J": p.band_j_ratio}
    expected = [BAND_D * (ratio[band] - 1) for band in BAND_BY_2026_VALUE.values()]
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
