"""First-time buyers' relief never raises Scotland's property tax (#3594).

Land and Buildings Transaction Tax (Scotland) Act 2013 Sch. 4A para. 1(1) says
that "Relief may be claimed", so a first-time buyer whom the main rates suit
better pays those.
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

RESIDENTIAL = "gov.revenue_scotland.lbtt.residential"
MAIN = f"{RESIDENTIAL}.rate"
FIRST = f"{RESIDENTIAL}.first_time_buyer_rate"

ZERO_RATES = {f"{MAIN}[{band}].rate": {"2026": 0} for band in range(1, 5)}
NO_2_PERCENT_BAND = {f"{MAIN}[1].rate": {"2026": 0}}

PRICES = [-1_000, 0, 175_000, 200_000, 300_000, 1_000_000]


def lbtt(year, prices, first, changes=None, region="SCOTLAND", additional=0):
    """One household a price: a couple, and a lodger in every other home."""
    people, benunits, households = {}, {}, {}
    for i, price in enumerate(prices):
        members = [f"a{i}", f"b{i}"] + ([f"c{i}"] if i % 2 else [])
        people.update({name: {"age": {year: 30}} for name in members})
        benunits[f"couple{i}"] = {"members": members[:2]}
        if i % 2:
            benunits[f"second{i}"] = {"members": members[2:]}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: region},
            "main_residential_property_purchased": {year: price},
            "main_residential_property_purchased_is_first_home": {year: first},
            "additional_residential_property_purchased": {year: additional},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": households,
        },
        scenario=Scenario(parameter_changes=changes) if changes else None,
    )
    return np.asarray(
        simulation.calculate("land_and_buildings_transaction_tax", year), dtype=float
    )


def test_no_main_rates_leave_nothing_to_pay():
    assert (lbtt(2026, PRICES, True, ZERO_RATES) == 0).all()


def test_no_2_percent_band():
    # Nobody pays on the first 250,000. Then 50,000 x 5% = 2,500, and
    # 75,000 x 5% + 425,000 x 10% + 250,000 x 12% = 76,250.
    tax = lbtt(2026, PRICES, True, NO_2_PERCENT_BAND)
    assert tax == pytest.approx([0, 0, 0, 0, 2_500, 76_250], abs=0.01)
    np.testing.assert_array_equal(tax, lbtt(2026, PRICES, False, NO_2_PERCENT_BAND))


def test_a_dearer_relief_is_not_claimed():
    """Relief at 2% from nothing costs up to 145,000 x 2% = 2,900 more than the main rates."""
    changes = {f"{FIRST}[1].threshold": {"2026": 0}}
    # 0; 55,000 x 2%; 105,000 x 2% + 50,000 x 5%.
    assert lbtt(2026, [100_000, 200_000, 300_000], True, changes) == (
        pytest.approx([0, 1_100, 4_600], abs=0.01)
    )


def test_the_reform_ends_with_its_year():
    # 75,000 x 2% + 50,000 x 5% = 4,000.
    assert lbtt(2027, [300_000], True, ZERO_RATES) == pytest.approx([4_000], abs=0.01)


def test_an_additional_home_is_taxed_as_before():
    # 8% of 100,000 under the reform, and nothing for the first home.
    assert lbtt(2026, [300_000], True, ZERO_RATES, additional=100_000) == (
        pytest.approx([8_000], abs=0.01)
    )


@pytest.mark.parametrize("region", ["LONDON", "WALES", "NORTHERN_IRELAND"])
def test_other_nations_pay_none(region):
    assert (lbtt(2026, PRICES, True, ZERO_RATES, region) == 0).all()


# The relief saves 30,000 x 2% = 600. In 2020-21 the main nil-rate band went up
# after 30 April, so the year keeps the usual rates.
@pytest.mark.parametrize("year", [2019, 2020, 2021, 2024, 2026, 2030])
def test_current_law_does_not_change(year):
    assert lbtt(year, [300_000], True) == pytest.approx([4_000], abs=0.01)
    assert lbtt(year, [300_000], False) == pytest.approx([4_600], abs=0.01)
