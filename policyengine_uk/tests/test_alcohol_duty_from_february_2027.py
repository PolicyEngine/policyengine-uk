"""Alcohol duty from 1 February 2027 (#3284).

HMRC's Budget 2026 page "Alcohol Duty uprating and Small Producer Relief
changes" gives the nine rates from 1 February 2027, up 4.55% in line with RPI.
The model held the February 2026 rates for good.

A model year is 6 April to 5 April. In 2026-27 the old rates apply for 301
days and the new ones for the last 64 (1 February to 5 April 2027).
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

RATES = system.parameters.gov.hmrc.alcohol_duty.rates
RPI = system.parameters.gov.economic_assumptions.yoy_growth.obr.rpi

# Pounds per litre of pure alcohol: from 1 February 2026, from 1 February 2027.
PUBLISHED = {
    "low": (9.96, 10.41),
    "cider": (10.39, 10.86),
    "beer": (22.58, 23.61),
    "other": (26.61, 27.82),
    "high": (30.62, 32.01),
    "spirits": (33.99, 35.54),
    "draught_low": (8.58, 8.97),
    "draught_cider": (8.95, 9.36),
    "draught_other": (19.45, 20.34),
}


def duty(year, region="LONDON", scenario=None, **inputs):
    situation = {
        "people": {"adult": {"age": {year: 40}}},
        "benunits": {"family": {"members": ["adult"]}},
        "households": {
            "home": {
                "members": ["adult"],
                "region": {year: region},
                **{name: {year: value} for name, value in inputs.items()},
            }
        },
    }
    sim = Simulation(situation=situation, scenario=scenario)
    return float(sim.calculate("alcohol_duty", year)[0])


@pytest.mark.parametrize("name", PUBLISHED)
def test_rates_change_on_1_february_2027(name):
    before, after = PUBLISHED[name]
    rate = getattr(RATES, name)
    assert rate("2027-01-31") == before
    assert rate("2027-02-01") == after
    assert rate("2028-01-31") == after


@pytest.mark.parametrize("name", PUBLISHED)
def test_later_rates_rise_with_rpi_each_february_to_the_penny(name):
    rate = getattr(RATES, name)
    for year in range(2028, 2041):
        previous = rate(f"{year}-01-31")
        assert rate(f"{year}-02-01") == rate(f"{year}-12-31")
        # Half a penny of rounding, and the index's own fifth decimal place.
        expected = previous * (1 + RPI(f"{year}-01-01"))
        assert rate(f"{year}-02-01") == pytest.approx(expected, abs=0.0055)
        assert rate(f"{year}-02-01") == pytest.approx(
            round(rate(f"{year}-02-01"), 2), abs=1e-9
        )


def test_beer_drinker():
    """100 litres of 5% beer is 5 litres of alcohol.

    2025-26: 5 x (21.78 x 301 + 22.58 x 64) / 365 = 109.60. No change.
    2026-27: 5 x (22.58 x 301 + 23.61 x 64) / 365 = 113.80 (was 112.90).
    2027-28: 5 x (23.61 x 301 + 24.33 x 65) / 366 = 118.69. The February 2028
    rate is 23.61 x 1.0303 = 24.33 to the penny, and the year has a leap day.
    """
    beer = dict(beer_litres=100, beer_abv=0.05)
    assert duty(2025, **beer) == pytest.approx(109.60, abs=0.01)
    assert duty(2026, **beer) == pytest.approx(113.80, abs=0.01)
    assert duty(2027, **beer) == pytest.approx(118.69, abs=0.01)


@pytest.mark.parametrize(
    "inputs, expected",
    [
        # 5 litres x (19.45 x 301 + 20.34 x 64) / 365.
        (dict(beer_litres=100, beer_abv=0.05, beer_draught_share=1), 98.03),
        # 5 litres x (10.39 x 301 + 10.86 x 64) / 365.
        (dict(cider_litres=100, cider_abv=0.05), 52.36),
        # 5 litres x (8.95 x 301 + 9.36 x 64) / 365.
        (dict(cider_litres=100, cider_abv=0.05, cider_draught_share=1), 45.11),
        # 12 litres x (30.62 x 301 + 32.01 x 64) / 365.
        (dict(wine_litres=100, wine_abv=0.12), 370.36),
        # 4 litres x (33.99 x 301 + 35.54 x 64) / 365.
        (dict(spirits_litres=10, spirits_abv=0.4), 137.05),
        # 8 litres x (26.61 x 301 + 27.82 x 64) / 365.
        (dict(other_fermented_litres=100, other_fermented_abv=0.08), 214.58),
        # Just below 3.5%: 3.4 litres x (9.96 x 301 + 10.41 x 64) / 365.
        (dict(beer_litres=100, beer_abv=0.034), 34.13),
        # The same on draught: 3.4 x (8.58 x 301 + 8.97 x 64) / 365.
        (dict(beer_litres=100, beer_abv=0.034, beer_draught_share=1), 29.40),
        # At 8.5% the high rate starts: 8.5 x (30.62 x 301 + 32.01 x 64) / 365.
        (dict(beer_litres=100, beer_abv=0.085), 262.34),
        # No duty up to 1.2%, and none on nothing or less than nothing.
        (dict(beer_litres=100, beer_abv=0.012), 0),
        (dict(beer_litres=0, beer_abv=0.05), 0),
        (dict(beer_litres=-100, beer_abv=0.05), 0),
    ],
)
def test_products_in_2026_27(inputs, expected):
    assert duty(2026, **inputs) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_the_duty_is_the_same_in_every_nation(region):
    amount = duty(2027, region=region, beer_litres=100, beer_abv=0.05)
    assert amount == pytest.approx(118.69, abs=0.01)


def test_a_reform_for_one_year_replaces_the_whole_year():
    """£30 a litre for all of 2026-27: 5 x 30 = 150, both rates replaced."""
    reform = Scenario(
        parameter_changes={"gov.hmrc.alcohol_duty.rates.beer": {2026: 30}}
    )
    amount = duty(2026, scenario=reform, beer_litres=100, beer_abv=0.05)
    assert amount == pytest.approx(150, abs=0.01)
