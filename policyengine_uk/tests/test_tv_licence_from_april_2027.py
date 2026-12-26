"""The TV licence fee in 2027-28 (#3284).

The government said in February 2026 that the fee "will also rise in line with
CPI inflation in April 2027". The model kept £180 for good. No 2027-28 fee was
published by 24 December 2026, so the parameter holds a forecast.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

FEE = system.parameters.gov.dcms.bbc.tv_licence.colour
CPI = system.parameters.gov.economic_assumptions.yoy_growth.obr.consumer_price_index


def licence(year, region="LONDON", scenario=None, **inputs):
    """A couple aged 40 and a lodger's own family in one home with a TV."""
    inputs = {
        "household_owns_tv": True,
        "tv_licence_discount": 0,
        "would_evade_tv_licence_fee": False,
        **inputs,
    }
    situation = {
        "people": {name: {"age": {year: 40}} for name in ("a", "b", "lodger")},
        "benunits": {"couple": {"members": ["a", "b"]}, "l": {"members": ["lodger"]}},
        "households": {
            "home": {
                "members": ["a", "b", "lodger"],
                "region": {year: region},
                **{name: {year: value} for name, value in inputs.items()},
            }
        },
    }
    sim = Simulation(situation=situation, scenario=scenario)
    return float(sim.calculate("tv_licence", year)[0])


def test_the_forecast_follows_the_cpi_forecast():
    """£180 x 1.0311 = £185.60, or £185.50 to the nearest 50p.

    When this fails, either a new CPI forecast moved the fee, and the value and
    note in colour.yaml need the new figure, or the published fee has replaced
    the forecast, and this test should give way to it.
    """
    raised = FEE("2026-04-30") * (1 + CPI("2026-01-01"))
    assert FEE("2027-04-30") == round(raised * 2) / 2


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_a_home_with_two_families_pays_one_licence(region):
    assert licence(2026, region) == 180
    assert licence(2027, region) == 185.5


def test_discounts_and_homes_without_a_tv():
    """Half of £185.50 is £92.75."""
    assert licence(2027, tv_licence_discount=0.5) == 92.75
    assert licence(2027, tv_licence_discount=1) == 0
    assert licence(2027, household_owns_tv=False) == 0


def test_the_fee_is_held_once_the_settlement_ends():
    for year in range(2028, 2041):
        assert FEE(f"{year}-04-30") == 185.5


def test_a_reform():
    reform = Scenario(parameter_changes={"gov.dcms.bbc.tv_licence.colour": {2027: 100}})
    assert licence(2027, scenario=reform) == 100
