"""A household enters each purchase once. Survey buyers represent later buyers."""

import pytest
from policyengine_core.data import Dataset
from policyengine_core.errors import SituationParsingError

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

MAIN = "property_purchased"
EXTRA = "additional_residential_property_purchased"
SHOP = "non_residential_property_purchased"
SDLT = "stamp_duty_land_tax"
LBTT = "land_and_buildings_transaction_tax"
LTT = "land_transaction_tax"


def purchase(region="LONDON", order="ab", **entries):
    return Simulation(
        situation={
            "people": {p: {} for p in order + "c"},
            "households": {
                "buyer": {
                    "members": list(order),
                    "region": {2025: region},
                    "main_residence_value": {y: 300_000 for y in range(2025, 2029)},
                    **entries,
                },
                "other": {"members": ["c"], "region": {2025: region}},
            },
        }
    )


@pytest.mark.parametrize("order", ["ab", "ba"])
def test_home_bought_once(order):
    sim = purchase(order=order, property_purchased={2026: True})
    # FA 2003 s55 Table A: 125,000 × 2% + 50,000 × 5%.
    assert [sim.calculate(SDLT, y).tolist() for y in (2026, 2027, 2028)] == [
        [5_000.0000, 0],
        [0, 0],
        [0, 0],
    ]


@pytest.mark.parametrize(
    "region,name,value,tax,amount",
    [
        ("LONDON", MAIN, True, SDLT, 5_000.0000),
        # Sch 4ZA: 125,000 × 5% + 125,000 × 7% + 50,000 × 10%.
        ("LONDON", EXTRA, 300_000, SDLT, 20_000.0000),
        # Table B: 100,000 × 2% + 150,000 × 5%.
        ("LONDON", SHOP, 400_000, SDLT, 9_500.0000),
        # LBTT and ADS: 105,000 × 2% + 50,000 × 5% + 300,000 × 8%.
        ("SCOTLAND", EXTRA, 300_000, LBTT, 28_600.0000),
        # Welsh Table 2: 180,000 × 5% + 70,000 × 8.5% + 50,000 × 10%.
        ("WALES", EXTRA, 300_000, LTT, 19_950.0000),
    ],
)
def test_june_after_an_earlier_purchase(region, name, value, tax, amount):
    sim = purchase(region, **{name: {2025: value, "2026-06": value}})
    assert sim.calculate(tax, 2026).tolist() == [amount, 0]
    assert sim.calculate(tax, 2027).tolist() == [0, 0]


def test_two_year_purchase_entry():
    sim = purchase(**{EXTRA: {"year:2026-04:2": 300_000}})
    assert sim.calculate(SDLT, 2027).tolist() == [20_000.0000, 0]
    assert sim.calculate(SDLT, 2028).tolist() == [0, 0]


def test_day_is_rejected():
    with pytest.raises(SituationParsingError, match="needs whole years"):
        purchase(**{EXTRA: {"2026-06-12": 300_000}})


@pytest.mark.parametrize("entries", [{}, {MAIN: {2026: False}}])
def test_no_main_purchase(entries):
    sim = purchase(**entries)
    for year in (2026, 2027):
        assert sim.calculate(SDLT, year).tolist() == [0, 0]


def test_projected_buyers():
    class Buyers(Dataset):
        def __init__(self):
            pass

        def load_dataset(self):
            return {
                "person_id": {2026: [1, 2]},
                "person_benunit_id": {2026: [1, 2]},
                "person_household_id": {2026: [1, 2]},
                "benunit_id": {2026: [1, 2]},
                "household_id": {2026: [1, 2]},
                "household_weight": {2026: [1.0, 1.0]},
                "region": {2026: ["LONDON", "LONDON"]},
                "age": {2026: [35, 40]},
                "tenure_type": {2026: ["OWNED_OUTRIGHT"] * 2},
                "council_tax": {2026: [0, 0]},
                "rent": {2026: [0, 0]},
                MAIN: {2026: [True, False]},
                EXTRA: {2026: [300_000, 0]},
                SHOP: {2026: [400_000, 0]},
            }

    sim = Simulation(dataset=Buyers())
    for year in (2026, 2027, 2028):
        for name in (MAIN, EXTRA, SHOP):
            actual = sim.calculate(name, year)
            # Prices grow with the projection. Compare with the same year's rows.
            projected = sim.dataset[year].household[name].to_numpy(dtype=actual.dtype)
            assert actual.tobytes() == projected.tobytes()
            assert actual[0] > 0 and actual[1] == 0
