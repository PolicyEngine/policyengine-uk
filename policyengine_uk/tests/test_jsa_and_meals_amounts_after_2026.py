"""Contributory JSA and Housing Benefit meals amounts after 2026-27 (#3284).

Both rise in each April's up-rating order. The model stopped them at April
2026. DWP's "Proposed benefit and pension rates 2027 to 2028" gives the April
2027 amounts: the April 2026 ones raised by 3.5% and rounded to 5p.
"""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.system import system

DWP = system.parameters.gov.dwp
MEALS = DWP.housing_benefit.ineligible_charges.meals
INDEX = system.parameters.gov.benefit_uprating_cpi

# (parameter, April 2026, proposed for April 2027)
AMOUNTS = [
    (DWP.JSA.contrib.amount_18_24, 75.65, 78.30),
    (DWP.JSA.contrib.amount_over_25, 95.55, 98.90),
    (MEALS.at_least_three_a_day.aged_16_or_over, 37.30, 38.60),
    (MEALS.at_least_three_a_day.under_16, 18.95, 19.60),
    (MEALS.fewer_than_three_a_day.aged_16_or_over, 24.90, 25.75),
    (MEALS.fewer_than_three_a_day.under_16, 12.45, 12.90),
    (MEALS.breakfast_only, 4.50, 4.65),
]


@pytest.mark.parametrize(
    "parameter, in_2026, in_2027", AMOUNTS, ids=lambda x: getattr(x, "name", None)
)
def test_amounts_match_dwps_proposed_rates(parameter, in_2026, in_2027):
    assert parameter("2026-04-30") == in_2026
    assert parameter("2027-04-30") == pytest.approx(in_2027, abs=1e-9)


@pytest.mark.parametrize(
    "parameter", [row[0] for row in AMOUNTS], ids=lambda parameter: parameter.name
)
def test_later_amounts_rise_with_september_cpi_to_5p(parameter):
    for year in range(2028, 2041):
        value, previous = parameter(f"{year}-04-30"), parameter(f"{year - 1}-04-30")
        growth = INDEX(f"{year}-04-30") / INDEX(f"{year - 1}-04-30")
        assert value == pytest.approx(previous * growth, abs=0.025 + 1e-6), year
        assert value * 20 == pytest.approx(round(value * 20), abs=1e-6), year


def claim(year, people, variable="jsa_contrib_calculated", scenario=None):
    """Each person is a claimant with assessed facts, in a family of their own."""
    situation = {
        "people": {
            name: {
                "age": {year: age},
                "jsa_contrib_use_assessed_award": {year: True},
                "jsa_contrib_assessed_conditions_met": {year: True},
                "would_claim_jsa_contrib": {year: True},
                "jsa_contrib_assessed_payable_weeks": {year: weeks},
                "jsa_contrib_assessed_weekly_net_earnings": {year: earnings},
            }
            for name, (age, weeks, earnings) in people.items()
        },
        "benunits": {name: {"members": [name]} for name in people},
        "households": {"home": {"members": list(people)}},
    }
    sim = Simulation(situation=situation, scenario=scenario)
    return sim.calculate(variable, year).tolist()


def test_jsa_claimants_in_2027_28():
    """26 weeks at 98.90 is 2,571.40; at 78.30 is 2,035.80.

    £25 a week of earnings takes £20 off (£5 is disregarded):
    26 x (98.90 - 20) = 2,051.40. Earnings of £103.90 take off all £98.90.
    """
    people = {
        "aged_25": (25, 26, 0),
        "aged_24": (24, 26, 0),
        "part_time": (40, 26, 25),
        "earns_too_much": (40, 26, 103.90),
        "no_weeks": (40, 0, 0),
        "over_26_weeks": (40, 30, 0),
        "negative_weeks": (40, -5, 0),
        "negative_earnings": (40, 26, -10),
    }
    expected = [2571.40, 2035.80, 2051.40, 0, 0, 2571.40, 0, 2571.40]
    assert claim(2027, people) == pytest.approx(expected, abs=0.01)


def test_jsa_in_2026_27_is_unchanged():
    """26 x 95.55 = 2,484.30."""
    amounts = claim(2026, {"adult": (40, 26, 0)})
    assert amounts == pytest.approx([2484.30], abs=0.01)


def test_a_jsa_reform():
    """26 x 110 = 2,860."""
    reform = Scenario(
        parameter_changes={"gov.dwp.JSA.contrib.amount_over_25": {2027: 110}}
    )
    amounts = claim(2027, {"adult": (40, 26, 0)}, scenario=reform)
    assert amounts == pytest.approx([2860], abs=0.01)


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_meals_for_two_families_in_2027_28(region):
    """A couple with a child of 10, part board: (25.75 x 2 + 12.90) x 52 = 3,348.80.
    A single boarder with breakfast only: 4.65 x 52 = 241.80."""
    year = 2027
    situation = {
        "people": {
            "parent_1": {"age": {year: 40}},
            "parent_2": {"age": {year: 38}},
            "child": {"age": {year: 10}},
            "boarder": {"age": {year: 70}},
        },
        "benunits": {
            "family": {
                "members": ["parent_1", "parent_2", "child"],
                "meals_included_in_rent": {year: "FEWER_THAN_THREE_A_DAY"},
            },
            "single": {
                "members": ["boarder"],
                "meals_included_in_rent": {year: "BREAKFAST_ONLY"},
            },
        },
        "households": {
            "home": {
                "members": ["parent_1", "parent_2", "child", "boarder"],
                "region": {year: region},
            }
        },
    }
    amounts = Simulation(situation=situation).calculate(
        "housing_benefit_meals_deduction", year
    )
    assert amounts.tolist() == pytest.approx([3348.80, 241.80], abs=0.01)
