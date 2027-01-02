"""Nineteen council tenants worked out by hand: SI 2006/214 and SR 2006/406."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_hb_payroll_reliefs import worker
from policyengine_uk.tests.test_part_2_capital_income_properties import (
    LOCATIONS,
    NI_LOCATION,
    situation,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
MAIDSTONE, CARDIFF, GLASGOW = LOCATIONS
EDINBURGH = ("SCOTLAND", "CITY_OF_EDINBURGH")


def w(pension, pay=0, tax=-1, share=0, **extra):
    facts = worker(pension, pay, tax, share, **extra)
    if not pay:
        del facts["employment_income_tax_paid"]
    return facts


def car(value):
    return w(15_000, 2_000, 400, benefits_in_kind=value)


def share(capital):
    facts = w(14_070, 2_500, 600, 1_500, self_employment_income=200)
    return facts | {"part_2_capital_value": capital}


def loss(**extra):
    return w(15_570, 3_000, 600, trading_loss=2_000, benefits_in_kind=4_000, **extra)


def mixed(profit):
    return w(
        12_570, 500, 200, benefits_in_kind=4_000, self_employment_income=profit
    )


HOMES = {
    "1": (2026, NI_LOCATION, 15_000, car(82_999), w(10_000), 11_321.13),
    "2": (2026, NI_LOCATION, 15_000, car(83_000), w(10_000), 11_321.13),
    "3": (2026, NI_LOCATION, 15_000, car(83_001), w(10_000), 11_321.13),
    "4": (2026, NI_LOCATION, 15_000, car(93_000), w(10_000), 11_971.13),
    "5": (2026, NI_LOCATION, 15_000, car(108_140), w(10_000), 12_955.23),
    "6": (2026, NI_LOCATION, 15_000, car(118_000), w(10_000), 12_955.23),
    "7": (
        2026,
        CARDIFF,
        15_000,
        w(14_570, 3_000, 700, self_employment_income=200, benefits_in_kind=5_000),
        w(8_000),
        12_095.93,
    ),
    "8": (
        2026,
        NI_LOCATION,
        15_000,
        w(8_000, 1_500, 150, benefits_in_kind=2_500),
        w(18_000),
        11_059.83,
    ),
    "9a": (
        2026,
        NI_LOCATION,
        15_000,
        w(16_000, 3_000, 600),
        w(10_000, 500, 100, benefits_in_kind=4_000),
        10_021.13,
    ),
    "9b limit": (
        2026,
        NI_LOCATION,
        15_000,
        w(16_000, 3_000, 600),
        w(13_000, benefits_in_kind=4_000),
        8_907.03,
    ),
    "10a": (2026, MAIDSTONE, 13_000, share(10_000), w(12_570), 8_589.23),
    "10b": (2026, MAIDSTONE, 13_000, share(10_000.01), w(12_570), 7_809.23),
    "11a": (
        2026,
        GLASGOW,
        15_000,
        w(16_000, 4_000, 800, self_employment_income=300),
        w(7_800, care_hours=35),
        9_975.19,
    ),
    "11b": (
        2023,
        EDINBURGH,
        15_000,
        w(16_000, 4_000, 800, self_employment_income=300),
        w(8_000, care_hours=35),
        7_978.81,
    ),
    "12a": (2026, NI_LOCATION, 15_000, loss(), w(13_000), 8_350.63),
    "12b limit": (2026, MAIDSTONE, 15_000, loss(), w(13_000), 8_870.63),
    "12c": (
        2026,
        MAIDSTONE,
        15_000,
        loss(self_employment_income=100),
        w(13_000),
        8_298.63,
    ),
    "13a": (
        2026,
        NI_LOCATION,
        15_000,
        w(14_000, 3_000, 700, benefits_in_kind=5_000),
        w(13_570, 2_000, 500, 1_000),
        8_740.63,
    ),
    "13b limit": (2026, MAIDSTONE, 15_000, mixed(10), mixed(0), 12_012.73),
}


@pytest.mark.parametrize("home", HOMES)
def test_home(home):
    year, place, rent, first, second, expected = HOMES[home]
    cases = [(place, pair, 0, False) for pair in ((first, second), (second, first))]
    sim = Simulation(situation=situation(year, cases, rent=rent))
    found = [round(float(x), 4) for x in sim.calculate("housing_benefit", year)]
    print(home, expected, found)
    assert found == pytest.approx([expected] * 2, abs=0.01), home
