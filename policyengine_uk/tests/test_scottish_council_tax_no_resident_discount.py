"""The council tax discount for a Scottish home with no resident (issue #3303).

SSI 2005/51 regulation 3 and SSI 2013/45 regulation 3 give 50% by default
until 31 March 2026. From 1 April 2026 (SSI 2026/169) the 50% covers only a
dwelling that is no one's sole or main residence, so not an occupied home.
"""

import pytest

from policyengine_uk import Simulation

RATE = "council_tax_discount_rate"
MULTIPLE = "gov.local_authorities.council_tax.discounts.no_resident_multiple.scotland"
# Ages in each home: a home with no resident has nobody aged 18 or over.
HOMES = [[17], [10, 17.99], [18], [17, 18], [18, 40], [40, 40, 10]]


def rates(year, region="SCOTLAND", reform=None):
    people, benunits, households = {}, {}, {}
    for h, ages in enumerate(HOMES):
        members = [f"p{h}_{m}" for m in range(len(ages))]
        people |= {name: {"age": {year: age}} for name, age in zip(members, ages)}
        benunits[f"b{h}"] = {"members": members}
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    simulation = Simulation(situation=situation, reform=reform)
    return list(simulation.calculate(RATE, year))


@pytest.mark.parametrize("year", [2005, 2012, 2013, 2015, 2017, 2020, 2024, 2025])
def test_half_off_with_no_resident_until_march_2026(year):
    assert rates(year) == [0.5, 0.5, 0.25, 0.25, 0, 0]


@pytest.mark.parametrize("year", [2026, 2027, 2030])
def test_occupied_homes_get_nothing_from_april_2026(year):
    assert rates(year) == [0, 0, 0.25, 0.25, 0, 0]


def test_other_nations_do_not_change():
    assert rates(2025, "SOUTH_EAST") == rates(2025, "WALES") == rates(2025)
    assert rates(2026, "SOUTH_EAST") == [0.5, 0.5, 0.25, 0.25, 0, 0]
    assert rates(2026, "WALES") == [0, 0, 0.25, 0.25, 0, 0]
    assert rates(2025, "NORTHERN_IRELAND") == [0] * len(HOMES)


def test_a_reform_moves_only_homes_with_no_resident():
    reform = {MULTIPLE: {"2025": 1}}
    assert rates(2025, reform=reform) == [0.25, 0.25, 0.25, 0.25, 0, 0]
