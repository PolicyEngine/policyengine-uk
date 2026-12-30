"""The Additional Dwelling Supplement began on 1 April 2016 (issue #3443).

LBTT(S)A 2013 Schedule 2A was inserted by asp 2016/11 for transactions with an
effective date on or after 1 April 2016. Amounts are worked out by hand from
SSI 2015/126 Table A (0% to £145,000, 2% to £250,000, 5% to £325,000, 10% to
£750,000, 12% above) and the supplement's rate on the whole price.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# Read on 30 April of each year.
SUPPLEMENT = {
    2015: 0,
    2016: 0.03,
    2017: 0.03,
    2018: 0.03,
    2019: 0.04,
    2022: 0.04,
    2023: 0.06,
    2024: 0.06,
    2025: 0.08,
    2026: 0.08,
}
BANDS = [
    (145_000, 250_000, 0.02),
    (250_000, 325_000, 0.05),
    (325_000, 750_000, 0.10),
    (750_000, np.inf, 0.12),
]


def tax(year, prices, region="SCOTLAND", main=0, reform=None):
    n = len(prices)
    situation = {
        "people": {f"p{i}": {"age": {year: 40}} for i in range(n)},
        "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
        "households": {
            f"h{i}": {
                "members": [f"p{i}"],
                "region": {year: region},
                "additional_residential_property_purchased": {year: price},
                "main_residential_property_purchased": {year: main},
            }
            for i, price in enumerate(prices)
        },
    }
    simulation = Simulation(situation=situation, reform=reform)
    return simulation.calculate("land_and_buildings_transaction_tax", year)


def test_no_supplement_in_2015_16():
    # £200,000: 2% of £55,000 = £1,100. With 3% of £200,000 it would be £7,100.
    # £39,999, £40,000 and £145,000 are within the nil band.
    # £345,000: £2,100 + £3,750 + £2,000 = £7,850.
    result = tax(2015, [200_000, 39_999, 40_000, 145_000, 345_000, 0])
    np.testing.assert_allclose(result, [1_100, 0, 0, 0, 7_850, 0], atol=0.01)


def test_supplement_from_2016_17():
    # £39,999 is below the £40,000 minimum. £40,000 pays 3% = £1,200.
    result = tax(2016, [200_000, 39_999, 40_000, 145_000])
    np.testing.assert_allclose(result, [7_100, 0, 1_200, 4_350], atol=0.01)


def test_main_home_is_unchanged_in_2015_16():
    # £200,000 main home and £200,000 second home: £1,100 each.
    result = tax(2015, [200_000], main=200_000)
    np.testing.assert_allclose(result, [2_200], atol=0.01)


def test_a_reform_can_still_charge_a_supplement_in_2015_16():
    reform = {
        "gov.revenue_scotland.lbtt.residential.additional_residence_surcharge": {
            "2015": 0.05
        }
    }
    np.testing.assert_allclose(tax(2015, [200_000], reform=reform), [11_100], atol=0.01)


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_no_lbtt_elsewhere(region):
    np.testing.assert_allclose(tax(2015, [200_000], region=region), [0])


@pytest.mark.parametrize("year", sorted(SUPPLEMENT))
def test_drawn_second_homes(year):
    rng = np.random.default_rng(year)
    prices = np.exp(rng.uniform(np.log(10_000), np.log(3_000_000), 200)).round()
    prices[:7] = [0, -1_000, 39_999, 40_000, 250_000, 325_000, 750_000]
    expected = sum(
        np.clip(prices - low, 0, high - low) * rate for low, high, rate in BANDS
    ) + np.where(prices >= 40_000, SUPPLEMENT[year] * prices, 0)
    np.testing.assert_allclose(tax(year, prices), expected, rtol=1e-5, atol=0.02)
