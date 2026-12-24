"""Each PIP activity descriptor scores the points the law gives it.

The expected points are typed from column 3 of the tables in Schedule 1 to
SI 2013/377, Part 2 (daily living) and Part 3 (mobility). Schedule 1 to
SSI 2022/54 gives the same points for Adult Disability Payment.
"""

import pytest

from policyengine_core.periods import period
from policyengine_uk import Simulation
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


def _simulation(people: dict, region: str = "LONDON") -> Simulation:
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
        }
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


@pytest.mark.parametrize(
    "component, evidence",
    [
        ("dl", {"pip_dl_communicating_verbally": {"2026": "E"}}),
        ("m", {"pip_m_moving_around": {"2026": "E"}}),
        ("dl", {"pip_dl_points": {"2026": 12}}),
        ("m", {"pip_m_points": {"2026": 12}}),
    ],
)
def test_a_category_for_one_person_covers_everyone_that_year(component, evidence):
    # A has 12 points for 2026. A category input for a year is stored for the
    # whole population, with NONE for anyone not given one.
    category = f"pip_{component}_category"

    def categories(a, year_of_bs_category):
        simulation = _simulation(
            {"a": a, "b": {category: {year_of_bs_category: "STANDARD"}}}
        )
        return list(simulation.calculate(category, 2026))

    assert categories(evidence, "2026") == ["NONE", "STANDARD"]
    # A category for each person, or one for an earlier or a later year, leaves
    # A's award alone.
    own = {**evidence, category: {"2026": "ENHANCED"}}
    assert categories(own, "2026") == ["ENHANCED", "STANDARD"]
    assert categories(evidence, "2025") == ["ENHANCED", "STANDARD"]
    assert categories(evidence, "2027") == ["ENHANCED", "NONE"]


@pytest.mark.parametrize("given", [{}, {"pip_dl_points": {"2026": 8}}])
def test_no_descriptor_arrays_are_built_when_none_is_given(given):
    person = _simulation({"person": given}).populations["person"]
    assert latest_descriptors(person, period("2026"), "dl") == ({}, {})
    # Nor for descriptors given only for a later year.
    person = _simulation({"person": {"pip_dl_preparing_food": {"2027": "F"}}})
    person = person.populations["person"]
    assert latest_descriptors(person, period("2026"), "dl") == ({}, {})
