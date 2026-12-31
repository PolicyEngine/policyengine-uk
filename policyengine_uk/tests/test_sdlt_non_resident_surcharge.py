"""Stamp duty is 2 points higher for buyers not resident in the UK (#3477).

Finance Act 2003 s. 75ZA adds 2% to each rate in the main, additional and
first-time buyers' tables, and Schedule 9A para. 2(3)(a) exempts a price below
£40,000. Both date from 1 April 2021 (Finance Act 2021 Sch. 16 para. 6).
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

SURCHARGE = "gov.hmrc.stamp_duty.residential.purchase.non_resident.surcharge"
FLAG = "residential_property_purchased_by_non_uk_resident"


def stamp_duty(year, homes, variable="stamp_duty_land_tax", changes=None):
    """One row a household: a couple, and a second family in every other one."""
    people, benunits, households = {}, {}, {}
    for i, home in enumerate(homes):
        members = [f"a{i}", f"b{i}"] + ([f"c{i}"] if i % 2 else [])
        people.update({name: {"age": {year: 40}} for name in members})
        benunits[f"couple{i}"] = {"members": members[:2]}
        if i % 2:
            benunits[f"second{i}"] = {"members": members[2:]}
        households[f"h{i}"] = {
            "members": members,
            **{k: {year: v} for k, v in {"region": "LONDON", **home}.items()},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": households,
        },
        scenario=Scenario(parameter_changes=changes) if changes else None,
    )
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def main(price, first=False, non_resident=True, **other):
    return {
        "main_residential_property_purchased": price,
        "main_residential_property_purchased_is_first_home": first,
        FLAG: non_resident,
        **other,
    }


def additional(price, non_resident=True):
    return {"additional_residential_property_purchased": price, FLAG: non_resident}


def test_a_non_resident_buyer_of_a_main_home_pays_two_points_more():
    # 125,000 x 2% + 250,000 x 5% = 15,000, plus 500,000 x 2%.
    assert stamp_duty(2026, [main(500_000), main(500_000, non_resident=False)]) == (
        pytest.approx([25_000, 15_000], abs=0.01)
    )


def test_the_surcharge_joins_each_table():
    homes = [
        # First-time buyer: 200,000 x 5% = 10,000, plus 10,000.
        main(500_000, first=True),
        # Additional home: 6,250 + 8,750 + 5,000 = 20,000, plus 6,000.
        additional(300_000),
        # Both at once: 15,000 + 10,000 and 20,000 + 6,000.
        {**main(500_000), **additional(300_000)},
    ]
    expected = [20_000, 26_000, 51_000]
    assert stamp_duty(2026, homes) == pytest.approx(expected, abs=0.01)


def test_the_lowest_price_is_40_000_for_each_purchase():
    homes = [
        main(39_999.99),
        main(40_000),
        # 40,000 x (5% + 2%).
        additional(40_000),
        additional(39_999.99),
        # Neither purchase reaches 40,000, though the two together do.
        {**main(39_000), **additional(39_000)},
        main(0),
        main(-100_000),
    ]
    expected = [0, 800, 2_800, 0, 0, 0, 0]
    assert stamp_duty(2026, homes) == pytest.approx(expected, abs=0.01)


# The model reads the rates of 30 April. Main rates on 500,000: 15,000, but
# nothing in 2021 and 12,500 in 2023 and 2024, when the bands were wider.
@pytest.mark.parametrize(
    "year, ordinary, extra",
    [
        (2015, 15_000, 0),
        (2019, 15_000, 0),
        (2020, 15_000, 0),
        (2021, 0, 10_000),
        (2022, 15_000, 10_000),
        (2023, 12_500, 10_000),
        (2024, 12_500, 10_000),
        (2025, 15_000, 10_000),
        (2030, 15_000, 10_000),
    ],
)
def test_the_surcharge_began_in_april_2021(year, ordinary, extra):
    homes = [main(500_000), main(500_000, non_resident=False)]
    assert stamp_duty(year, homes) == pytest.approx(
        [ordinary + extra, ordinary], abs=0.01
    )


def test_only_england_and_northern_ireland_charge_it():
    regions = ["NORTH_EAST", "NORTHERN_IRELAND", "SCOTLAND", "WALES"]
    homes = [main(500_000, region=region) for region in regions]
    assert stamp_duty(2026, homes) == pytest.approx([25_000, 25_000, 0, 0], abs=0.01)


def test_non_residential_property_bears_none():
    # 100,000 x 2% + 250,000 x 5%.
    home = {"non_residential_property_purchased": 500_000, FLAG: True}
    assert stamp_duty(2026, [home]) == pytest.approx([14_500], abs=0.01)


def test_it_counts_once_in_household_tax():
    homes = [main(500_000), main(500_000, non_resident=False)]
    tax = stamp_duty(2026, homes, "household_tax")
    # The second household has a second family, so compare like with like.
    alike = stamp_duty(2026, [homes[1], homes[0]], "household_tax")
    assert tax[0] - alike[0] == pytest.approx(10_000, abs=0.01)


def test_a_reform_of_one_year():
    changes = {SURCHARGE: {"2026": 0.05}}
    assert stamp_duty(2026, [main(500_000)], changes=changes) == (
        pytest.approx([40_000], abs=0.01)
    )
    assert stamp_duty(2027, [main(500_000)], changes=changes) == (
        pytest.approx([25_000], abs=0.01)
    )


@pytest.mark.parametrize("year", [2020, 2021, 2024, 2026])
def test_drawn_purchases(year):
    """The surcharge is 2% of each price from 40,000, whatever else is bought."""
    rng = np.random.default_rng(year)
    prices = np.round(rng.lognormal(12, 1.2, (60, 2)), 2)
    prices[rng.random((60, 2)) < 0.3] = 0
    draws = [
        {**main(float(a), first=bool(rng.random() < 0.5)), **additional(float(b))}
        for a, b in prices
    ]
    without = stamp_duty(year, [{**home, FLAG: False} for home in draws])
    extra = np.where(prices >= 40_000, prices * 0.02, 0).sum(axis=1)
    expected = without + (extra if year >= 2021 else 0)
    np.testing.assert_allclose(stamp_duty(year, draws), expected, rtol=1e-6, atol=0.02)
