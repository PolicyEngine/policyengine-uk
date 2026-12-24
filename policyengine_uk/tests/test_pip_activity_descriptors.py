"""Each PIP activity descriptor scores the points the law gives it.

The expected points are typed from column 3 of the tables in Schedule 1 to
SI 2013/377, Part 2 (daily living) and Part 3 (mobility). Schedule 1 to
SSI 2022/54 gives the same points for Adult Disability Payment.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_core.periods import period
from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.utils.pip import ACTIVITIES, latest_descriptors

# Points for descriptors a, b, c and so on, in the order of the Schedule.
SCHEDULE = {
    "pip_dl_preparing_food": [0, 2, 2, 2, 4, 8],
    "pip_dl_taking_nutrition": [0, 2, 2, 4, 6, 10],
    "pip_dl_managing_therapy": [0, 1, 2, 4, 6, 8],
    "pip_dl_washing_and_bathing": [0, 2, 2, 2, 3, 4, 8],
    "pip_dl_managing_toilet_needs": [0, 2, 2, 4, 6, 8],
    "pip_dl_dressing_and_undressing": [0, 2, 2, 2, 4, 8],
    "pip_dl_communicating_verbally": [0, 2, 4, 8, 12],
    "pip_dl_reading_and_understanding": [0, 2, 2, 4, 8],
    "pip_dl_engaging_with_people": [0, 2, 4, 8],
    "pip_dl_making_budgeting_decisions": [0, 2, 4, 6],
    "pip_m_planning_and_following_journeys": [0, 4, 8, 10, 10, 12],
    "pip_m_moving_around": [0, 4, 8, 10, 12, 12],
}
NOT_ASSESSED = -1


def _simulation(people: dict, region: str = "LONDON", **options) -> Simulation:
    """Adults aged 40, each in their own benefit unit and household."""
    return Simulation(
        situation={
            "people": {
                name: {"age": {"2026": 40}, **inputs} for name, inputs in people.items()
            },
            "benunits": {f"benunit_{name}": {"members": [name]} for name in people},
            "households": {
                f"household_{name}": {"members": [name], "region": {"2026": region}}
                for name in people
            },
        },
        **options,
    )


def test_the_inputs_offer_every_descriptor_in_the_schedule():
    variables = _simulation({"person": {}}).tax_benefit_system.variables
    assert {
        f"pip_{component}_{activity}"
        for component, activities in ACTIVITIES.items()
        for activity in activities
    } == set(SCHEDULE)
    for variable, points in SCHEDULE.items():
        names = [item.name for item in variables[variable].possible_values]
        assert names == ["NOT_GIVEN", *"ABCDEFG"[: len(points)]], variable
        assert variables[variable].default_value.index == 0, variable


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_each_descriptor_scores_its_schedule_points(region):
    cases = [
        (variable, letter, points)
        for variable, scores in SCHEDULE.items()
        for letter, points in zip("ABCDEFG", scores)
    ]
    simulation = _simulation(
        {
            f"person_{number}": {variable: {"2026": letter}}
            for number, (variable, letter, _) in enumerate(cases)
        },
        region,
    )
    assert set(simulation.calculate("uses_adp", 2026)) == {region == "SCOTLAND"}
    for component in ("dl", "m"):
        scored = simulation.calculate(f"pip_{component}_activity_points", 2026)
        assert scored.tolist() == [
            points if variable.startswith(f"pip_{component}_") else NOT_ASSESSED
            for variable, _, points in cases
        ]


def test_one_persons_descriptors_leave_everyone_else_alone():
    # A has descriptors for 2026, B a total for 2026, C a category for 2025
    # and D another activity's descriptor for 2026.
    simulation = _simulation(
        {
            "a": {"pip_dl_communicating_verbally": {"2026": "E"}},  # 12
            "b": {"pip_dl_points": {"2026": 8}},
            "c": {"pip_dl_category": {"2025": "ENHANCED"}},
            "d": {"pip_dl_engaging_with_people": {"2026": "D"}},  # 8
        }
    )
    assert simulation.calculate("pip_dl_activity_points", 2026).tolist() == [
        12,
        NOT_ASSESSED,
        NOT_ASSESSED,
        8,
    ]
    assert list(simulation.calculate("pip_dl_category", 2026)) == [
        "ENHANCED",
        "STANDARD",
        "ENHANCED",
        "STANDARD",
    ]


def test_earlier_descriptors_carry_forward_past_anothers_later_ones():
    # B's 2025 descriptor still scores in 2026, when only A has a new one.
    simulation = _simulation(
        {
            "a": {"pip_m_moving_around": {"2026": "C"}},  # 8
            "b": {"pip_m_moving_around": {"2025": "E"}},  # 12
        }
    )
    assert simulation.calculate("pip_m_activity_points", 2026).tolist() == [8, 12]
    assert list(simulation.calculate("pip_m_category", 2026)) == [
        "STANDARD",
        "ENHANCED",
    ]


# A person with 12 points from one descriptor for 2026, by component.
TWELVE_POINTS = {
    "dl": {"pip_dl_communicating_verbally": {"2026": "E"}},
    "m": {"pip_m_moving_around": {"2026": "E"}},
}
# Weekly enhanced and standard rates in 2026-27, the same for Adult Disability
# Payment. The mobility standard rate isn't needed here.
ENHANCED = {"dl": 114.60, "m": 80.00}
AWARDS = {
    ("LONDON", "dl"): "pip_dl",
    ("LONDON", "m"): "pip_m",
    ("SCOTLAND", "dl"): "adp_daily_living",
    ("SCOTLAND", "m"): "adp_mobility",
}
ADP_CATEGORY = {"dl": "adp_daily_living_category", "m": "adp_mobility_category"}


def _awards(people, region, component, *years):
    simulation = _simulation(people, region)
    awards = [simulation.calculate(AWARDS[region, component], y) for y in years]
    return awards[0] if len(years) == 1 else awards


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("component", ["dl", "m"])
@pytest.mark.parametrize("category_year", ["2025", "2026", "2027"])
@pytest.mark.parametrize("adp_category", [False, True])
def test_anothers_category_leaves_a_descriptor_award_alone(
    region, component, category_year, adp_category
):
    # A has 12 points for 2026. B's category for a year is stored for A too,
    # as NONE.
    category = ADP_CATEGORY[component] if adp_category else f"pip_{component}_category"
    people = {
        "a": TWELVE_POINTS[component],
        "b": {category: {category_year: "STANDARD"}},
    }
    years = (2025, 2026, 2027, 2028)
    with_b = [award[0] for award in _awards(people, region, component, *years)]
    alone = _awards({"a": people["a"]}, region, component, *years)
    assert with_b == [award[0] for award in alone]
    assert with_b[0] == 0
    assert with_b[1] == pytest.approx(ENHANCED[component] * 52, abs=0.05)
    assert min(with_b[2:]) > with_b[1]


def test_anothers_category_leaves_the_enhanced_rate_test_alone():
    simulation = _simulation(
        {
            "a": TWELVE_POINTS["dl"],
            "b": {"pip_dl_category": {"2026": "STANDARD"}},
            "c": {"pip_dl_category": {"2026": "ENHANCED"}},
        }
    )
    assert simulation.calculate("receives_enhanced_pip_dl", 2026).tolist() == [
        True,
        False,
        True,
    ]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("component", ["dl", "m"])
def test_what_a_person_with_descriptors_enters_beside_them(region, component):
    category, points = f"pip_{component}_category", f"pip_{component}_points"
    twelve = TWELVE_POINTS[component]
    earlier = {name: {"2024": letter["2026"]} for name, letter in twelve.items()}
    awards = _awards(
        {
            # An award given for the year wins.
            "standard": {**twelve, category: {"2026": "STANDARD"}},
            # NONE can't be told from an entry left out, so it doesn't count.
            "none": {**twelve, category: {"2026": "NONE"}},
            # Total points of zero say that there is no award,
            "zero": {**twelve, points: {"2026": 0}},
            # also after an award for an earlier year.
            "ended": {**earlier, category: {"2025": "STANDARD"}, points: {"2026": 0}},
            # The person's own later award still replaces their descriptors,
            # past the NONE stored for them in 2026.
            "later": {**earlier, category: {"2025": "STANDARD"}},
            "standard_only": {category: {"2026": "STANDARD"}},
        },
        region,
        component,
        2026,
    )
    enhanced = pytest.approx(ENHANCED[component] * 52, abs=0.05)
    standard = awards[5]
    assert 0 < standard < ENHANCED[component] * 52 - 1
    assert awards[1] == enhanced
    assert awards.tolist() == [standard, awards[1], 0, 0, standard, standard]


@pytest.mark.parametrize("component", ["dl", "m"])
def test_anothers_category_still_hides_total_points_without_descriptors(component):
    # A person with no descriptors is treated as before the descriptors
    # existed. Give everyone's category for the year, or none.
    category, points = f"pip_{component}_category", f"pip_{component}_points"
    people = {"a": {points: {"2026": 12}}, "b": {category: {"2026": "STANDARD"}}}
    assert _awards(people, "LONDON", component, 2026)[0] == 0
    # Total points count for a person who has a descriptor too.
    people["a"] = {**people["a"], **TWELVE_POINTS[component]}
    assert _awards(people, "LONDON", component, 2026)[0] > 0


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_a_dataset_with_categories_and_descriptors(region):
    # A category column gives everyone a category. NONE beside a descriptor
    # counts as not given, and total points of zero say that there's no award.
    ids = np.arange(3)
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": 40,
                "pip_dl_category": ["NONE", "STANDARD", "NONE"],
                "pip_dl_communicating_verbally": ["E", "NOT_GIVEN", "E"],
                "pip_dl_points": [NOT_ASSESSED, NOT_ASSESSED, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                "region": region,
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2026,
    )
    simulation = Simulation(dataset=dataset)
    award = AWARDS[region, "dl"]
    assert np.asarray(simulation.calculate(award, 2026)).tolist() == pytest.approx(
        [5_959.20, 3_988.40, 0], abs=0.05
    )
    enhanced, standard, nothing = np.asarray(simulation.calculate(award, 2027))
    assert enhanced > 5_959.20 and standard > 3_988.40 and nothing == 0


def test_a_reform_reaches_the_award_of_a_person_left_out_of_the_category():
    situation = {
        "a": TWELVE_POINTS["dl"],
        "b": {"pip_dl_category": {"2026": "ENHANCED"}},
    }
    baseline = _simulation(situation)
    reformed = _simulation(
        situation,
        reform={
            "gov.dwp.pip.daily_living.points_thresholds.enhanced": {
                "2025-01-01.2035-12-31": 13
            }
        },
    )
    assert baseline.calculate("pip_dl", 2026).tolist() == pytest.approx(
        [5_959.20, 5_959.20], abs=0.05
    )
    # A falls to the standard rate, 76.70 a week; B's award was given.
    assert reformed.calculate("pip_dl", 2026).tolist() == pytest.approx(
        [3_988.40, 5_959.20], abs=0.05
    )


def test_a_neutralised_category_pays_nobody():
    simulation = _simulation(
        {
            "a": TWELVE_POINTS["dl"],
            "b": {"pip_dl_category": {"2026": "ENHANCED"}},
        }
    )
    simulation.tax_benefit_system.neutralize_variable("pip_dl_category")
    assert simulation.calculate("pip_dl", 2026).tolist() == [0, 0]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_everyone_with_descriptors_gets_the_award_they_get_alone(region):
    rng = np.random.default_rng(1069)

    def random_inputs():
        inputs = {}
        for variable, choices in {
            "pip_dl_category": ["STANDARD", "ENHANCED"],
            "adp_daily_living_category": ["STANDARD", "ENHANCED"],
            "pip_dl_points": [0, 7, 8, 12],
            "pip_dl_communicating_verbally": list("ABCDE"),
            "pip_dl_engaging_with_people": list("ABCD"),
        }.items():
            for year in ("2024", "2025", "2026"):
                if rng.random() < 0.25:
                    value = choices[rng.integers(len(choices))]
                    inputs.setdefault(variable, {})[year] = value
        return inputs

    people = {f"person_{number}": random_inputs() for number in range(24)}
    years = (2025, 2026, 2027)
    together = _simulation(people, region)
    points = [together.calculate("pip_dl_activity_points", year) for year in years]
    described = np.array(points) != NOT_ASSESSED
    awards = np.array(
        [together.calculate(AWARDS[region, "dl"], year) for year in years]
    )
    assert described.sum() > 30
    for number, (name, inputs) in enumerate(people.items()):
        has = described[:, number]
        if has.any():
            alone = np.array(_awards({name: inputs}, region, "dl", *years))[:, 0]
            assert awards[has, number].tolist() == alone[has].tolist(), inputs


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize(
    "given",
    [{}, {"pip_dl_points": {"2026": 8}}, {"pip_dl_category": {"2026": "STANDARD"}}],
)
def test_activity_points_are_not_worked_out_when_nobody_has_a_descriptor(region, given):
    simulation = _simulation({"person": given}, region)
    for variable in ("pip", "receives_enhanced_pip_dl", *ADP_CATEGORY.values()):
        simulation.calculate(variable.removesuffix("_category"), 2026)
    for component in ("dl", "m"):
        holder = simulation.get_holder(f"pip_{component}_activity_points")
        assert holder.get_known_periods() == []


def test_activity_points_set_directly_count_for_that_year():
    simulation = _simulation({"a": {}, "b": {"pip_dl_points": {"2025": 12}}})
    simulation.set_input("pip_dl_activity_points", 2026, np.array([8, -1]))
    assert list(simulation.calculate("pip_dl_category", 2026)) == [
        "STANDARD",
        "ENHANCED",
    ]


@pytest.mark.parametrize("given", [{}, {"pip_dl_points": {"2026": 8}}])
def test_no_descriptor_arrays_are_built_when_none_is_given(given):
    person = _simulation({"person": given}).populations["person"]
    assert latest_descriptors(person, period("2026"), "dl") == ({}, {})
    # Nor for descriptors given only for a later year.
    person = _simulation({"person": {"pip_dl_preparing_food": {"2027": "F"}}})
    person = person.populations["person"]
    assert latest_descriptors(person, period("2026"), "dl") == ({}, {})
