"""The regional land shares against totals from their source table (#3099).

The totals come from Microcosm's stock_cells_value.json and
stock_cells_structure.json at commit 5e9e35dac8, built 13 November 2026. They
cover owner-occupied homes in England and Wales, in £ million: land per home
and mean value, each multiplied by private homes and the owner share, summed
over each region's cells. Dwellings are all homes in the table.
"""

import pytest

from policyengine_uk import parameters

# Region: (land, home value, dwellings)
TOTALS = {
    "NORTH_EAST": (87_257, 146_857, 1_297_805),
    "NORTH_WEST": (385_091, 553_385, 3_496_802),
    "YORKSHIRE": (262_089, 383_334, 2_566_685),
    "EAST_MIDLANDS": (270_481, 398_498, 2_256_022),
    "WEST_MIDLANDS": (332_426, 471_325, 2_658_920),
    "EAST_OF_ENGLAND": (566_878, 746_570, 2_892_010),
    "LONDON": (968_415, 1_107_520, 3_867_940),
    "SOUTH_EAST": (1_002_492, 1_273_040, 4_206_565),
    "SOUTH_WEST": (488_519, 646_318, 2_724_468),
    "WALES": (154_775, 235_790, 1_494_542),
}
# Outside the table, as its provenance record counts them.
DWELLINGS_OUTSIDE = {"SCOTLAND": 2_623_149, "NORTHERN_IRELAND": 848_541}


@pytest.fixture(scope="module")
def shares():
    return parameters(
        "2023-01-01"
    ).household.wealth.land.intensity.property_wealth_by_region


@pytest.mark.parametrize("region", TOTALS)
def test_share_is_land_over_home_value(shares, region):
    land, value, _ = TOTALS[region]
    assert shares[region] == pytest.approx(round(land / value, 3))


@pytest.mark.parametrize("region", DWELLINGS_OUTSIDE)
def test_placeholder_keeps_its_position_between_two_regions(shares, region):
    # The earlier 0.44 sat between the North East's 0.42 and North West's 0.47.
    position = (0.44 - 0.42) / (0.47 - 0.42)
    low, high = shares["NORTH_EAST"], shares["NORTH_WEST"]
    assert shares[region] == pytest.approx(round(low + position * (high - low), 2))


def test_unknown_is_the_dwelling_weighted_mean(shares):
    dwellings = {name: total[2] for name, total in TOTALS.items()} | DWELLINGS_OUTSIDE
    mean = sum(shares[name] * count for name, count in dwellings.items()) / sum(
        dwellings.values()
    )
    assert shares["UNKNOWN"] == pytest.approx(round(mean, 2))
