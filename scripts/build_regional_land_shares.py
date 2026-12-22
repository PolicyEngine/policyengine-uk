"""Print the regional land shares in household/wealth/land/intensity.yaml.

Run in an environment with PolicyEngine/microcosm's microcosm-build package,
at the commit the parameter file cites:

    python scripts/build_regional_land_shares.py

England and Wales: owner-occupied homes' land over their value in the housing
stock table (MSOA x council tax band), before the build's cap on a home's land.
This is the regional share that Microcosm's own land lookup falls back to.

Scotland and Northern Ireland are outside the table. Their earlier share, 0.44,
sat two fifths of the way from the North East's (0.42) to the North West's
(0.47). The same position is kept between the new shares.

UNKNOWN is the mean over regions, weighted by dwellings.
"""

import pandas as pd
from microcosm.build.uk_runtime.household_land_leaf import (
    overlay_cells,
    packaged_household_land_blocks,
)

REGIONS = {
    "E12000007": "LONDON",
    "E12000008": "SOUTH_EAST",
    "E12000006": "EAST_OF_ENGLAND",
    "E12000009": "SOUTH_WEST",
    "E12000005": "WEST_MIDLANDS",
    "E12000004": "EAST_MIDLANDS",
    "E12000002": "NORTH_WEST",
    "E12000003": "YORKSHIRE",
    "W92000004": "WALES",
    "E12000001": "NORTH_EAST",
}
DEVOLVED_POSITION = (0.44 - 0.42) / (0.47 - 0.42)
# Dwellings outside the table, as its provenance record counts them.
DWELLINGS_OUTSIDE = {"SCOTLAND": 2_623_149, "NORTHERN_IRELAND": 848_541}


def main() -> None:
    blocks = packaged_household_land_blocks()
    cells = overlay_cells(blocks.value, blocks.structure)
    shares = {
        name: round(cells.region_land_share[code], 3) for code, name in REGIONS.items()
    }
    low, high = shares["NORTH_EAST"], shares["NORTH_WEST"]
    devolved = round(low + DEVOLVED_POSITION * (high - low), 2)
    shares |= dict.fromkeys(DWELLINGS_OUTSIDE, devolved)

    regions = [blocks.value.msoa_region[code] for code in blocks.value.msoa]
    dwellings = pd.Series(blocks.value.voa_count).groupby(regions).sum()
    weights = {REGIONS[code]: count for code, count in dwellings.items()}
    weights |= DWELLINGS_OUTSIDE
    shares["UNKNOWN"] = round(
        sum(shares[name] * weights[name] for name in weights) / sum(weights.values()),
        2,
    )
    print(f"cost level {cells.kappa}; value block {cells.value_block_sha256}")
    for name, share in shares.items():
        print(f"{name}: {share}")


if __name__ == "__main__":
    main()
