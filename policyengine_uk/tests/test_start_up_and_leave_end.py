"""Start-up periods, adoption and leave apply to the year entered (#3286).

What follows from them and lasts goes on: a couple's nomination of the adopter or
foster parent as responsible carer (SI 2013/376 reg 86(4)), and an adopted child's
place in targeted childcare (SI 2014/2147 reg 1(2)).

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


# 16 hours a week at the 2025-26 minimum wage of £12.21 are £10,158.72 a year.
@pytest.mark.parametrize("profit, amount", [(10_158, 0), (10_159, 1_000)])
def test_the_minimum_income_counts_again_after_a_start_up_period(profit, amount):
    simulation = parent({TFC_START_UP: {2024: True}}, 0)
    for year in (2024, 2025):
        simulation.set_input("self_employment_income", year, [profit, 0])
    assert top_up(simulation)[:2] == [1_000, amount]


ADOPTER = "uc_is_adopter_in_first_year"
FOSTER = "uc_is_responsible_foster_parent_of_child_under_one"
NOMINEE = "uc_is_responsible_carer"
TARGETED = "targeted_childcare_entitlement"
# 2026-27: a couple with one child have at most 12 x (£666.97 + £303.94).
COUPLE = 11_650.92
# £19,827.60 for a carer's 30 hours a week at £12.71, less £1,451.52 tax and £435.46
# National Insurance.
CARER_FLOOR = 17_940.62


def families(homes):
    """2025-26 and 2026-27. Each home has a trader with a profit of £6,000 and 35
    hours a week, a partner with pay of £10,000 and fewer hours, and one child."""
    years = (2025, 2026)
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, home in enumerate(homes):
        people = {
            "trader": {
                "age": dict.fromkeys(years, 35),
                "self_employment_income": dict.fromkeys(years, 6_000),
                "hours_worked": dict.fromkeys(years, 1_820),
                **home.get("trader", {}),
            },
            "partner": {
                "age": dict.fromkeys(years, 35),
                "employment_income": dict.fromkeys(years, 10_000),
                "hours_worked": dict.fromkeys(years, 1_000),
                **home.get("partner", {}),
            },
            "child": {
                "age": {2025: home["child_age"] - 1, 2026: home["child_age"]},
                **home.get("child", {}),
            },
        }
        if home.get("single"):
            del people["partner"]
        names = [f"{name} {i}" for name in people]
        situation["people"] |= dict(zip(names, people.values(), strict=True))
        situation["benunits"][f"family {i}"] = {
            "members": names,
            "would_claim_uc": dict.fromkeys(years, True),
        }
        situation["households"][f"home {i}"] = {
            "members": names,
            "region": dict.fromkeys(years, home.get("region", "LONDON")),
        }
    return Simulation(situation=situation)


@pytest.mark.parametrize("fact", [ADOPTER, FOSTER])
@pytest.mark.parametrize(
    "child_age, award",
    [
        # The nominee's child is 2: work preparation only, so no floor (Welfare
        # Reform Act 2012 s. 21(1)(aa)).
        (2, COUPLE - 0.55 * (6_000 + 10_000 - 8_520)),
        # From 3 the carer's floor of 30 hours applies beside the partner's pay. In
        # Scotland 1% less tax on £3,967 raises it by £39.67.
        (3, COUPLE - 0.55 * (CARER_FLOOR + 10_000 - 8_520)),
    ],
)
def test_the_nomination_outlasts_the_year(fact, child_age, award):
    homes = [
        {"region": nation, "child_age": child_age, "trader": {fact: {2025: True}}}
        for nation in NATIONS
    ]
    simulation = families(homes)
    assert not simulation.calculate(fact, 2026).any()
    assert simulation.calculate(NOMINEE, 2026).tolist() == [True, False, False] * 4
    scottish = award - (0.55 * 39.67 if child_age == 3 else 0)
    assert simulation.calculate("universal_credit", 2026).tolist() == pytest.approx(
        [award, scottish, award, award], abs=0.02
    )


def test_a_later_nomination_or_adoption_replaces_the_earlier_one():
    before = {ADOPTER: {2025: True}}
    homes = [
        {"trader": before, "partner": {ADOPTER: {2026: True}}},
        # The other home's later entry changes nothing here.
        {"trader": before},
    ]
    simulation = families([{**home, "child_age": 2} for home in homes])
    nominated = simulation.calculate(NOMINEE, 2026).reshape(2, 3).tolist()
    assert nominated == [[False, True, False], [True, False, False]]
    entered = {
        "trader": {**before, NOMINEE: {2026: False}},
        "partner": {NOMINEE: {2026: True}},
        "child_age": 2,
    }
    # The trader's full floor uses up the award.
    assert families([entered]).calculate("universal_credit", 2026)[0] == 0


@pytest.mark.parametrize(
    "first, second", [(ADOPTER, ADOPTER), (FOSTER, ADOPTER), (ADOPTER, FOSTER)]
)
def test_the_later_of_two_nominations_in_turn_stands(first, second):
    # SI 2013/376 reg 86(2) to (4): one nominee, and the later nomination replaces
    # the earlier. The trader works more hours, so hours would name the partner.
    home = {
        "partner": {first: {2024: True}},
        "trader": {second: {2025: True}},
        "child_age": 2,
    }
    simulation = families([home])
    assert simulation.calculate(NOMINEE, 2026).tolist() == [True, False, False]
    award = COUPLE - 0.55 * (6_000 + 10_000 - 8_520)
    assert simulation.calculate("universal_credit", 2026)[0] == pytest.approx(
        award, abs=0.02
    )


def test_an_adopted_childs_free_place_outlasts_the_year():
    # £8.90 x 15 hours x 38 weeks, for two of three terms at 2 and one at 3. The
    # couple earn £16,000, over the £15,400 of the route through Universal Credit.
    term = 8.90 * 15 * 38 / 3
    adopted = {"trader": {ADOPTER: {2025: True}}}
    left_care = "child_left_care_status"
    homes = [
        {**adopted, "child_age": 2},
        {**adopted, "child_age": 3},
        {**adopted, "child_age": 4},
        {**adopted, "child_age": 2, "child": {left_care: {2026: "NO"}}},
        {**adopted, "child_age": 2, "region": "WALES"},
        {"child_age": 2},
    ]
    amounts = families(homes).calculate(TARGETED, 2026).reshape(6, 3)[:, 2]
    assert amounts.tolist() == pytest.approx([2 * term, term, 0, 0, 0, 0], abs=0.01)


def test_a_single_adopter_has_the_carers_rules_after_the_year():
    # Alone with a child: 12 x (£424.90 + £303.94) = £8,746.08.
    single = {"single": True, "trader": {ADOPTER: {2025: True}}}
    simulation = families([{**single, "child_age": age} for age in (2, 3)])
    assert simulation.calculate("universal_credit", 2026).tolist() == pytest.approx(
        [8_746.08, 8_746.08 - 0.55 * (CARER_FLOOR - 8_520)], abs=0.02
    )
