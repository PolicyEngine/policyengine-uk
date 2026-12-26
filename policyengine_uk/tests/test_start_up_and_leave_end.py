"""Start-up periods, adoption and leave apply to the year entered (#3286).

The ordinary Universal Credit start-up and adopter periods last 12 months
(SI 2013/376 regulations 63 and 89). The annual childcare input approximates
two different declaration rules (SI 2015/448 regulation 11 and SI 2022/1134
regulation 17).

By hand: the government adds 20% of the cost of childcare, so £5,000 of childcare
brings £1,000.
"""

import pytest

from policyengine_uk import Simulation

NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
YEARS = (2024, 2025, 2026, 2027)
START_UP = "uc_is_in_startup_period"
TFC_START_UP = "tax_free_childcare_self_employment_start_up_period"
TFC_ABSENCE = "tax_free_childcare_qualifying_temporary_absence"


def traders(facts, reform=None):
    """In each nation, a self-employed couple. Only the first of them has the
    facts, and their profits are far below the minimum income floor."""
    trader = {
        "age": {2024: 35},
        "self_employment_income": {2024: 4_000},
        "hours_worked": {2024: 1_900},
        "employment_status": {2024: "FT_SELF_EMPLOYED"},
    }
    situation = {"people": {}, "benunits": {}, "households": {}}
    for nation in NATIONS:
        pair = [f"{nation} entered", f"{nation} partner"]
        situation["people"] |= {pair[0]: {**trader, **facts}, pair[1]: trader}
        situation["benunits"][nation] = {"members": pair}
        situation["households"][nation] = {"members": pair, "region": {2024: nation}}
    return Simulation(situation=situation, reform=reform)


def parent(facts, profit=4_000):
    """A lone parent with a child of 2 and £5,000 of childcare every year."""
    every_year = dict.fromkeys(YEARS, 5_000)
    return Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2024: 35},
                    "self_employment_income": {2024: profit},
                    **facts,
                },
                "child": {"age": {2024: 2}, "childcare_expenses": every_year},
            },
            "benunits": {
                "family": {
                    "members": ["parent", "child"],
                    "would_claim_tfc": {2024: True},
                    "would_claim_uc": {2024: False},
                }
            },
            "households": {
                "home": {"members": ["parent", "child"], "region": {2024: "WALES"}}
            },
        }
    )


def top_up(simulation):
    return [
        round(float(simulation.calculate("tax_free_childcare", year).sum()), 2)
        for year in YEARS
    ]


@pytest.mark.parametrize(
    "fact",
    [
        START_UP,
        "uc_is_adopter_in_first_year",
        "uc_is_responsible_foster_parent_of_child_under_one",
    ],
)
def test_the_minimum_income_floor_returns_the_year_after(fact):
    simulation = traders({fact: {2024: True}})
    entered = simulation.calculate("uc_mif_applies", 2024)
    assert entered.tolist() == [False, True] * 4
    for year in YEARS[1:]:
        assert simulation.calculate("uc_mif_applies", year).tolist() == [True] * 8


def test_a_start_up_period_that_crosses_into_the_next_year_can_be_entered_twice():
    simulation = traders({START_UP: {2024: True, 2025: True}})
    applies = [simulation.calculate("uc_mif_applies", year)[0] for year in YEARS]
    assert applies == [False, False, True, True]


def test_the_floor_returns_under_a_reform_and_its_baseline():
    reform = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2024": 0.6}}
    simulation = traders({START_UP: {2024: True}}, reform)
    for copy in (simulation, simulation.baseline, simulation.clone()):
        applies = [copy.calculate("uc_mif_applies", year)[0] for year in YEARS]
        assert applies == [False, True, True, True]


@pytest.mark.parametrize(
    "fact, profit", [(TFC_START_UP, 4_000), (TFC_START_UP, 1), (TFC_ABSENCE, 0)]
)
def test_tax_free_childcare_stops_the_year_after(fact, profit):
    assert top_up(parent({fact: {2024: True}}, profit)) == [1_000, 0, 0, 0]


def test_tax_free_childcare_continues_where_the_profit_is_enough():
    # 16 hours a week at any year's minimum wage is far below £30,000.
    simulation = parent({TFC_START_UP: {2024: True}}, 30_000)
    assert top_up(simulation) == [1_000] * 4


def test_leave_entered_as_no_gives_the_same_as_nothing():
    facts = {TFC_ABSENCE: {2024: False}}
    assert top_up(parent(facts, 0)) == top_up(parent({}, 0)) == [0] * 4
