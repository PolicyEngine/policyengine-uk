import pytest

from policyengine_uk import Simulation


def test_later_publication_replaces_only_that_authoritys_projection():
    years = (2026, 2027, 2028)
    homes = [
        ("SOUTH_EAST", "MAIDSTONE"),
        ("WALES", "CARDIFF"),
        ("NORTHERN_IRELAND", "BELFAST"),
    ]
    situation = {
        "people": {name: {"age": dict.fromkeys(years, 40)} for _, name in homes},
        "benunits": {name: {"members": [name]} for _, name in homes},
        "households": {
            name: {
                "members": [name],
                "region": dict.fromkeys(years, region),
                "local_authority": dict.fromkeys(years, name),
            }
            for region, name in homes
        },
    }
    simulation = Simulation(
        situation=situation,
        reform={
            "gov.local_authorities.council_tax.band_d.amounts.MAIDSTONE": {
                "2027-01-01.2031-12-31": 2600,
            }
        },
        trace=True,
    )
    # Maidstone starts again at £2,600 × 1.0561 / 1.0017. Cardiff still
    # compounds both years from £2,013.18. Belfast has domestic rates.
    for year, expected in (
        (2028, [2741.20, 2315.20, 0]),
        (2027, [2600, 2159.35, 0]),
        (2026, [2502.59, 2013.18, 0]),
    ):
        assert simulation.calculate("council_tax_band_d_amount", year) == pytest.approx(
            expected, abs=0.01
        )
