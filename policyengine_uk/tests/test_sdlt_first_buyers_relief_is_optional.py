"""First-time buyers' relief never raises stamp duty (#3478).

Finance Act 2003 Sch. 6ZA para. 1(1) says that "Relief may be claimed", so a
first-time buyer whom the main rates suit better pays those.
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

MAIN = "gov.hmrc.stamp_duty.residential.purchase.main.subsequent"
FIRST = "gov.hmrc.stamp_duty.residential.purchase.main.first"


def zero_rates(year):
    return {f"{MAIN}[{band}].rate": {str(year): 0} for band in range(1, 5)}


def nil_rate_band_to_500_000(year):
    return {
        f"{MAIN}[1].rate": {str(year): 0},
        f"{MAIN}[2].threshold": {str(year): 500_000},
    }


def stamp_duty(year, prices, first, changes=None, region="LONDON", home="purchased"):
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
            "main_residence_value": {year: price},
            "main_residential_property_purchased": {year: price},
            "main_residential_property_purchased_is_first_home": {year: first},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": households,
        },
        scenario=Scenario(parameter_changes=changes) if changes else None,
    )
    variable = {
        "purchased": "stamp_duty_land_tax",
        "assumed": "main_residence_sdlt_if_first_purchase",
    }[home]
    return np.asarray(simulation.calculate(variable, year), dtype=float)


PRICES = [-1_000, 0, 300_000, 400_000, 500_000, 500_000.01, 1_000_000]


@pytest.mark.parametrize("home", ["purchased", "assumed"])
@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
def test_no_main_rates_leave_nothing_to_pay(home, region):
    assert (stamp_duty(2026, PRICES, True, zero_rates(2026), region, home) == 0).all()


def test_a_nil_rate_band_wider_than_the_relief():
    # The relief ends above 500,000. At 1,000,000 everyone pays
    # 425,000 x 5% + 75,000 x 10% = 28,750.
    changes = nil_rate_band_to_500_000(2026)
    prices = [400_000, 500_000, 1_000_000]
    first_buyers = stamp_duty(2026, prices, True, changes)
    assert first_buyers == pytest.approx([0, 0, 28_750], abs=0.01)
    np.testing.assert_array_equal(
        first_buyers, stamp_duty(2026, prices, False, changes)
    )


def test_the_reform_ends_with_its_year():
    # 200,000 x 5% = 10,000.
    assert stamp_duty(2027, [500_000], True, zero_rates(2026)) == (
        pytest.approx([10_000], abs=0.01)
    )


def test_a_dearer_relief_is_not_claimed_at_any_price():
    """Relief at 5% from nothing costs more than the main rates up to 500,000."""
    changes = {f"{FIRST}.rate[1].threshold": {"2026": 0}}
    prices = [100_000, 250_000, 500_000]
    # 0; 125,000 x 2%; 2,500 + 250,000 x 5%.
    assert stamp_duty(2026, prices, True, changes) == (
        pytest.approx([0, 2_500, 15_000], abs=0.01)
    )


# 5% of the price over 300,000, or over 425,000 in 2023 and 2024. There was no
# relief on 30 April of 2015 to 2017 and 2021: 2,500 + 7,500, or nothing in 2021.
@pytest.mark.parametrize(
    "year, tax",
    [
        (2015, 10_000),
        (2017, 10_000),
        (2018, 5_000),
        (2020, 5_000),
        (2021, 0),
        (2022, 5_000),
        (2024, 0),
        (2026, 5_000),
    ],
)
def test_current_law_does_not_change(year, tax):
    assert stamp_duty(year, [400_000], True) == pytest.approx([tax], abs=0.01)
