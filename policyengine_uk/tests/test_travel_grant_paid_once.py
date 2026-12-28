"""Travel costs are repaid once, in the year they are entered for (#3286).

The student pays the first £303, and nobody can claim "the same expenses more
than once" (gov.uk/travel-grants-students-england).

By hand: £2,000 - £303 = £1,697.
"""

import pytest

from policyengine_uk import Simulation

YEARS = (2025, 2026, 2027, 2028)
EXPENSES = "travel_grant_eligible_expenses"
ABROAD = "travel_grant_abroad_placement"
CLINICAL = "travel_grant_clinical_placement"


def grants(facts, region="LONDON", reform=None, baseline=False):
    """What a student with the facts, and a flatmate without them, get."""
    student = {
        "age": {2025: 20},
        "would_claim_travel_grant": {2025: True},
        "travel_grant_household_income": {year: 0 for year in YEARS},
        "travel_grant_income_assessed_support": {year: True for year in YEARS},
    }
    simulation = Simulation(
        situation={
            "people": {"student": {**student, **facts}, "flatmate": student},
            "benunits": {
                "one": {"members": ["student"]},
                "two": {"members": ["flatmate"]},
            },
            "households": {
                "home": {
                    "members": ["student", "flatmate"],
                    "region": {2025: region},
                }
            },
        },
        reform=reform,
    )
    if baseline:
        simulation = simulation.baseline
    paid = [simulation.calculate("travel_grant", year) for year in YEARS]
    assert [float(year[1]) for year in paid] == [0] * 4
    return [round(float(year[0]), 2) for year in paid]


@pytest.mark.parametrize("placement", [ABROAD, CLINICAL])
def test_costs_are_repaid_in_the_year_entered(placement):
    facts = {placement: {2025: True}, EXPENSES: {2025: 2_000}}
    assert grants(facts) == [1_697, 0, 0, 0]


def test_a_placement_in_each_of_two_years_is_paid_in_each():
    facts = {ABROAD: {2025: True, 2027: True}, EXPENSES: {2025: 2_000, 2027: 1_303}}
    assert grants(facts) == [1_697, 0, 1_000, 0]


@pytest.mark.parametrize("placement", [ABROAD, CLINICAL])
def test_costs_in_two_years_of_one_placement_are_paid_in_both(placement):
    # A placement entered once can last: only its costs belong to one year.
    facts = {placement: {2025: True}, EXPENSES: {2025: 2_000, 2026: 1_303}}
    assert grants(facts) == [1_697, 1_000, 0, 0]


def test_costs_in_a_year_after_the_placement_ended_bring_nothing():
    facts = {
        ABROAD: {2025: True, 2026: False},
        EXPENSES: {2025: 2_000, 2026: 2_000},
    }
    assert grants(facts) == [1_697, 0, 0, 0]


@pytest.mark.parametrize("spent, paid", [(0, 0), (-50, 0), (303, 0), (304, 1)])
def test_costs_around_the_first_303_pounds(spent, paid):
    facts = {ABROAD: {2025: True}, EXPENSES: {2025: spent}}
    assert grants(facts) == [paid, 0, 0, 0]


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_only_england_pays_it(region):
    facts = {ABROAD: {2025: True}, EXPENSES: {2025: 2_000}}
    assert grants(facts, region) == [0, 0, 0, 0]


def test_a_reform_and_its_baseline_pay_once():
    facts = {ABROAD: {2025: True}, EXPENSES: {2025: 2_000}}
    reform = {"gov.dfe.travel_grant.initial_contribution": {"2025": 0}}
    assert grants(facts, reform=reform) == [2_000, 0, 0, 0]
    assert grants(facts, reform=reform, baseline=True) == [1_697, 0, 0, 0]
