"""The council tax disabled band reduction charges the band below.

SI 1992/554 reg 4 (England and Wales) and SI 1992/1335 reg 4 (Scotland). A band
A home pays 5/9 of Band D. The two payments tied to council tax bands follow the
band charged.
"""

import itertools

import pytest

from policyengine_uk import Simulation

HAS = "has_council_tax_disabled_band_reduction"
PLACES = {
    "SOUTH_EAST": ("MAIDSTONE", "ABCDEFGH"),
    "WALES": ("CARDIFF", "ABCDEFGHI"),
    "SCOTLAND": ("CITY_OF_EDINBURGH", "ABCDEFGH"),
    "NORTHERN_IRELAND": ("BELFAST", "ABCDEFGH"),
}
# Shares of Band D, starting with the reduced band A share.
NINTHS = [n / 9 for n in (5, 6, 7, 8, 9, 11, 13, 15, 18, 21)]
SCOTTISH = [n / 360 for n in (200, 240, 280, 320, 360, 473, 585, 705, 882)]


def simulate(homes, year, reform=None):
    """Homes of (region, band, reduced, adults), all in one simulation."""
    people, benunits, households = {}, {}, {}
    for i, (region, band, reduced, adults) in enumerate(homes):
        members = [f"p{i}_{j}" for j in range(adults)]
        people |= {name: {"age": {year: 40}} for name in members}
        benunits[f"b{i}"] = {"members": members}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: region},
            "local_authority": {year: PLACES[region][0]},
            "council_tax_band": {year: band},
        }
        # Leave the input out where false, as most callers will.
        if reduced:
            households[f"h{i}"][HAS] = {year: True}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def all_homes():
    return [
        (region, band, reduced, adults)
        for region, (_, bands) in PLACES.items()
        for band, reduced, adults in itertools.product(bands, (False, True), (1, 2))
    ]


@pytest.mark.parametrize("year", [2015, 2016, 2017, 2022, 2025, 2026])
def test_every_band_is_charged_the_share_below(year):
    homes = all_homes()
    simulation = simulate(homes, year)
    band_d = simulation.calculate("council_tax_band_d_amount", year)
    charge = simulation.calculate("simulated_council_tax_less_discounts", year)
    rebate = simulation.calculate("ebr_council_tax_rebate", year)
    energy = simulation.calculate("household_energy_payment", year)
    for i, (region, band, reduced, adults) in enumerate(homes):
        if region == "NORTHERN_IRELAND":
            assert charge[i] == rebate[i] == energy[i] == 0
            continue
        shares = SCOTTISH if region == "SCOTLAND" and year >= 2017 else NINTHS
        share = shares["ABCDEFGHI".index(band) + (not reduced)]
        discount = 0.25 if adults == 1 else 0
        assert charge[i] == pytest.approx(
            band_d[i] * share * (1 - discount), rel=1e-5
        ), homes[i]
        to_band_d = band in "ABCD" or (band == "E" and reduced)
        in_wales_any_band = region == "WALES" and reduced
        assert rebate[i] == (150 if year == 2022 and to_band_d else 0), homes[i]
        assert energy[i] == (
            100 if year == 2026 and (to_band_d or in_wales_any_band) else 0
        ), homes[i]


def test_reforms_reach_the_reduction():
    root = "gov.local_authorities.council_tax."
    homes = [("SOUTH_EAST", "A", True, 2), ("SOUTH_EAST", "E", True, 2)]
    reform = {
        root + "disabled_band_reduction.band_a_ratio": {"2026": 0.5},
        root + "band_ratios.england.D": {"2026": 0.9},
    }
    simulation = simulate(homes, 2026, reform)
    charge = simulation.calculate("simulated_council_tax_less_discounts", 2026)
    assert list(charge) == pytest.approx([2502.59 * 0.5, 2502.59 * 0.9])
