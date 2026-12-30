"""Direct calculations before and after Welsh and Scottish commencement."""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEARS = (2003, 2014, 2015, 2017, 2018)
COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def cases():
    # £200,000 each for a home, an additional home, other land and each rent.
    # WSI 2018/128 Tables 1–4: £700 + (£5,400 + £1,300), £500 and £500.
    # SSI 2015/126 Tables A–C: twice £1,100, £1,500 and £500, plus
    # 3% of £200,000 from 2016 (LBTT Act schedule 2A).
    for year in YEARS:
        for tax, total, start, home, other in (
            ("ltt", "land_transaction_tax", 2018, 7_400, 500),
            (
                "lbtt",
                "land_and_buildings_transaction_tax",
                2015,
                2_200 if year == 2015 else 8_200,
                1_500,
            ),
        ):
            nation = "WALES" if tax == "ltt" else "SCOTLAND"
            liable = (np.array(COUNTRIES) == nation) & (year >= start)
            # Welsh residential purchases and lease components are calculated
            # before the total applies the country check.
            active = (year >= start) if tax == "ltt" else liable
            residential = home * active
            commercial = other * liable
            rent = 500 * active
            amount = (home + other + 500) * liable
            for variable, expected in {
                total: amount,
                f"expected_{tax}": amount,
                f"{tax}_liable": liable,
                f"{tax}_on_transactions": residential + commercial,
                f"{tax}_on_residential_property_transactions": residential,
                f"{tax}_on_non_residential_property_transactions": commercial,
                f"{tax}_on_rent": rent,
                f"{tax}_on_residential_property_rent": 0,
                f"{tax}_on_non_residential_property_rent": rent,
            }.items():
                yield pytest.param(year, variable, expected, id=f"{year}-{variable}")


@pytest.fixture(scope="module")
def purchases():
    situation = {"people": {}, "benunits": {}, "households": {}}
    for country in COUNTRIES:
        situation["people"][country] = {"age": {year: 40 for year in YEARS}}
        situation["benunits"][country] = {"members": [country]}
        situation["households"][country] = {
            "members": [country],
            "country": {year: country for year in YEARS},
            "main_residential_property_purchased": {year: 200_000 for year in YEARS},
            "main_residential_property_purchased_is_first_home": {
                year: False for year in YEARS
            },
            "additional_residential_property_purchased": {
                year: 200_000 for year in YEARS
            },
            "non_residential_property_purchased": {year: 200_000 for year in YEARS},
            "rent": {year: 200_000 for year in YEARS},
            "non_residential_rent": {year: 200_000 for year in YEARS},
            "new_residential_lease_rent_net_present_value_reported": {
                year: 200_000 for year in YEARS
            },
            "new_non_residential_lease_rent_net_present_value_reported": {
                year: 200_000 for year in YEARS
            },
        }
    return Simulation(situation=situation)


@pytest.mark.parametrize("year,variable,expected", list(cases()))
def test_no_tax_before_april_2018(purchases, year, variable, expected):
    simulation = purchases.clone(clone_tax_benefit_system=False)
    np.testing.assert_allclose(
        simulation.calculate(variable, year), expected, atol=0.01
    )
