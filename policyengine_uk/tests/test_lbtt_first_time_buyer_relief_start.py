"""First-time buyer relief in Scotland began on 30 June 2018 (issue #3444).

LBTT(S)A 2013 Schedule 4A, inserted by SSI 2018/221, takes the first £175,000
out of tax for purchases from 30 June 2018 under contracts from 9 February 2018.
Until then SSI 2015/126 Table A charged every buyer from £145,000. The model
reads property tax rates on 30 April, so the relief appears from 2019-20.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

PRICES = [145_000, 145_001, 160_000, 175_000, 200_000, 250_000, 345_000, 0]


def tax(year, prices, first=True, region="SCOTLAND", additional=0, reform=None):
    n = len(prices)
    situation = {
        "people": {f"p{i}": {"age": {year: 30}} for i in range(n)},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
        "households": {
            f"h{i}": {
                "members": [f"p{i}"],
                "region": {year: region},
                "main_residential_property_purchased": {year: price},
                "main_residential_property_purchased_is_first_home": {year: first},
                "additional_residential_property_purchased": {year: additional},
            }
            for i, price in enumerate(prices)
        },
    }
    simulation = Simulation(situation=situation, reform=reform)
    return simulation.calculate("land_and_buildings_transaction_tax", year)


@pytest.mark.parametrize("year", [2015, 2016, 2017, 2018])
def test_ordinary_rates_before_the_relief(year):
    # 2% above £145,000: £15,000 -> £300, £30,000 -> £600, £55,000 -> £1,100,
    # £105,000 -> £2,100. £345,000: £2,100 + £3,750 + £2,000 = £7,850.
    expected = [0, 0.02, 300, 600, 1_100, 2_100, 7_850, 0]
    np.testing.assert_allclose(tax(year, PRICES), expected, atol=0.01)


@pytest.mark.parametrize("year", [2019, 2020, 2021, 2024, 2026])
def test_relief_from_2019_20(year):
    # £175,000 free: £200,000 -> £500, £250,000 -> £1,500, £345,000 -> £7,250.
    expected = [0, 0, 0, 0, 500, 1_500, 7_250, 0]
    np.testing.assert_allclose(tax(year, PRICES), expected, atol=0.01)


@pytest.mark.parametrize("year", range(2015, 2028))
def test_drawn_purchases(year):
    """A first-time buyer pays what others pay, less at most £600 once the
    relief exists, and nothing less before it."""
    rng = np.random.default_rng(year)
    prices = np.exp(rng.uniform(np.log(10_000), np.log(3_000_000), 150)).round()
    prices[:3] = [0, -1_000, 145_000]
    ordinary = tax(year, prices, first=False)
    first = tax(year, prices)
    relief = np.clip(prices - 145_000, 0, 30_000) * 0.02 if year >= 2019 else 0
    np.testing.assert_allclose(first, ordinary - relief, rtol=1e-6, atol=0.05)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_no_lbtt_elsewhere(region):
    np.testing.assert_allclose(tax(2016, [200_000], region=region), [0])


def test_a_reform_can_bring_the_relief_forward():
    path = "gov.revenue_scotland.lbtt.residential.first_time_buyer_rate[1].threshold"
    result = tax(2016, [200_000], reform={path: {"2016": 175_000}})
    np.testing.assert_allclose(result, [500], atol=0.01)
