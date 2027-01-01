"""Each PIP activity descriptor scores the points the law gives it.

The expected points are typed from column 3 of the tables in Schedule 1 to
SI 2013/377, Part 2 (daily living) and Part 3 (mobility). Schedule 1 to
SSI 2022/54 gives the same points for Adult Disability Payment.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_core.parameters import Parameter, ParameterNode
from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable
from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import (
    InputLeftOutWarning,
    UKSingleYearDataset,
)
from policyengine_uk.data.economic_assumptions import YEAR_SPECIFIC_INPUTS
from policyengine_uk.tests.test_car_ved_reduction import NO_CATEGORY, duty
from policyengine_uk.utils.pip import ACTIVITIES, latest_descriptors
from policyengine_uk.utils.supplied_inputs import set_model_value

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


def _simulation(people: dict, region="LONDON", **options) -> Simulation:
    """Adults aged 40, each in their own benefit unit and household. ``region``
    is one name, or one for each person, from 2024 on."""
    regions = region if isinstance(region, dict) else dict.fromkeys(people, region)
    return Simulation(
        situation={
            "people": {
                name: {"age": {"2024": 40}, **inputs} for name, inputs in people.items()
            },
            "benunits": {f"benunit_{name}": {"members": [name]} for name in people},
            "households": {
                f"household_{name}": {
                    "members": [name],
                    "region": {"2024": regions[name]},
                }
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


def _schedule(region, year):
    """Whose payment a person gets. In the model everyone in Scotland has moved
    to Adult Disability Payment by 2026. Before that, these people get PIP."""
    return region if year >= 2026 else "LONDON"


def _entered(inputs, variable, year, missing):
    """What a person entered for a variable for ``year`` or earlier."""
    return {
        int(when): value
        for when, value in inputs.get(variable, {}).items()
        if int(when) <= year and value != missing
    }


def _expected(inputs, region, component, year):
    """The category that a person's own entries give in ``year``, or None if
    they have no descriptor or activity points for the component by then.

    Written out from the rule, without the model's code: the latest year with
    an entry decides. Within a year the order is the Adult Disability Payment
    category (where that is paid), the PIP category, total points, activity points
    and descriptors.
    """

    def band(points):
        return "ENHANCED" if points >= 12 else "STANDARD" if points >= 8 else "NONE"

    prefix = f"pip_{component}"
    letters = {
        variable: _entered(inputs, variable, year, "NOT_GIVEN")
        for variable in SCHEDULE
        if variable.startswith(prefix)
    }
    activity = _entered(inputs, f"{prefix}_activity_points", year, NOT_ASSESSED)
    if not activity and not any(letters.values()):
        return None
    total = _entered(inputs, f"{prefix}_points", year, NOT_ASSESSED)
    categories = [_entered(inputs, f"{prefix}_category", year, "NONE")]
    if _schedule(region, year) == "SCOTLAND":
        categories.insert(0, _entered(inputs, ADP_CATEGORY[component], year, "NONE"))
    for when in range(year, 2020, -1):
        for category in categories:
            if when in category:
                return category[when]
        for points in (total, activity):
            if when in points:
                return band(points[when])
        if any(when in given for given in letters.values()):
            return band(
                sum(
                    SCHEDULE[variable]["ABCDEFG".index(given[max(given)])]
                    for variable, given in letters.items()
                    if given
                )
            )


def _paid(simulation, regions, component, year):
    """The category at which each person's award is paid, from the amount."""
    gov = simulation.tax_benefit_system.parameters(year).gov
    name = {"dl": "daily_living", "m": "mobility"}[component]
    payments = {
        "LONDON": gov.dwp.pip[name],
        "SCOTLAND": gov.social_security_scotland.adult_disability_payment[name],
    }
    amounts = {
        region: simulation.calculate(AWARDS[region, component], year)
        for region in payments
    }
    paid = []
    for person, region in enumerate(regions):
        rates = payments[_schedule(region, year)]
        weekly = sum(amount[person] for amount in amounts.values()) / 52
        bands = {"NONE": 0, "STANDARD": rates.standard, "ENHANCED": rates.enhanced}
        paid += [name for name, rate in bands.items() if abs(weekly - rate) < 0.005]
    assert len(paid) == len(regions)
    return paid


# Each kind of entry for one year, for both components.
KINDS = {
    "descriptors": {
        "pip_dl_engaging_with_people": "D",  # 8
        "pip_m_planning_and_following_journeys": "C",  # 8
    },
    "activity points": {"pip_dl_activity_points": 8, "pip_m_activity_points": 8},
    "total points": {"pip_dl_points": 8, "pip_m_points": 8},
    "PIP category": {"pip_dl_category": "STANDARD", "pip_m_category": "STANDARD"},
    "ADP category": {
        "adp_daily_living_category": "STANDARD",
        "adp_mobility_category": "STANDARD",
    },
}


@pytest.mark.parametrize("b_year", ["2025", "2026", "2027"])
@pytest.mark.parametrize("b_kind", KINDS)
@pytest.mark.parametrize("a_kind", ["descriptors", "activity points"])
def test_anothers_entry_leaves_an_award_alone(a_kind, b_kind, b_year):
    # A has 12 points for each component for 2026. B's entry, of any kind and
    # for any year, is stored for A too, with the variable's default.
    twelve = {
        "descriptors": {**TWELVE_POINTS["dl"], **TWELVE_POINTS["m"]},
        "activity points": {
            "pip_dl_activity_points": {"2026": 12},
            "pip_m_activity_points": {"2026": 12},
        },
    }[a_kind]
    entry = {variable: {b_year: value} for variable, value in KINDS[b_kind].items()}
    regions = ["LONDON", "LONDON", "SCOTLAND", "SCOTLAND"]
    names = ["a_london", "b_london", "a_scotland", "b_scotland"]
    simulation = _simulation(
        dict(zip(names, [twelve, entry, twelve, entry])), dict(zip(names, regions))
    )
    for component in ("dl", "m"):
        for year in (2025, 2026, 2027, 2028):
            paid = _paid(simulation, regions, component, year)
            a = "ENHANCED" if year >= 2026 else "NONE"
            b = "STANDARD" if year >= int(b_year) else "NONE"
            # An Adult Disability Payment category gives no PIP.
            adp = {region: _schedule(region, year) == "SCOTLAND" for region in regions}
            b_paid = {
                region: b if adp[region] or b_kind != "ADP category" else "NONE"
                for region in regions
            }
            assert paid == [a, b_paid["LONDON"], a, b_paid["SCOTLAND"]], (
                component,
                year,
            )
    enhanced = simulation.calculate("has_enhanced_pip_dl_award", 2026)
    assert enhanced.tolist() == [True, False, False, False]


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
def test_anothers_category_leaves_total_points_without_descriptors_alone(component):
    # SI 2013/377 regs 5, 6 and 24. Twelve points give the enhanced rate,
    # £114.60 for daily living or £80 for mobility, for 52 weeks.
    category, points = f"pip_{component}_category", f"pip_{component}_points"

    def award(a):
        people = {"a": a, "b": {category: {"2026": "STANDARD"}}}
        simulation = Simulation(
            situation={
                "people": {
                    name: {"age": {"2026": 40}, **inputs}
                    for name, inputs in people.items()
                },
                "benunits": {name: {"members": [name]} for name in people},
                "households": {
                    "household": {"members": ["a", "b"], "region": {"2026": "LONDON"}}
                },
            }
        )
        return simulation.calculate(f"pip_{component}", 2026)[0]

    total = {points: {"2026": 12}}
    expected = {"dl": 5959.2000, "m": 4160.0000}
    assert award(total) == pytest.approx(expected[component], abs=0.001)
    # Total points count for a person who has a descriptor too.
    assert award({**total, **TWELVE_POINTS[component]}) > 0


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


NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def _adults_dataset(year, regions, **columns):
    """Made-up adults aged 40, each in a household of their own."""
    ids = np.arange(len(regions))
    person = {
        "person_id": ids,
        "person_benunit_id": ids,
        "person_household_id": ids,
        "age": 40,
        **columns,
    }
    household = {
        "household_id": ids,
        "household_weight": 1.0,
        "region": regions,
        "tenure_type": "OWNED_OUTRIGHT",
        "rent": 0.0,
        "council_tax": 0.0,
    }
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(household),
        fiscal_year=year,
    )


def _daily_living(simulation, year):
    names = ("pip_dl", "adp_daily_living")
    return sum(np.asarray(simulation.calculate(name, year)) for name in names)


@pytest.mark.parametrize(
    "column, value",
    [("pip_dl_preparing_food", "F"), ("pip_dl_activity_points", 8)],
)
def test_a_later_assessment_outlasts_a_projected_entry(column, value):
    # F, "cannot prepare and cook food", scores 8: the standard rate, 73.90 x 52
    # = 3,842.80 in 2025. Zero points in 2026 end the award for good. Main has
    # no descriptors.
    dataset = _adults_dataset(2025, NATIONS, **{column: [value] * 4})
    simulation = Simulation(dataset=dataset)
    simulation.set_input("pip_dl_points", 2026, np.zeros(4))
    # Ask for the later years first as well as last.
    for year in (2028, 2027, 2025, 2026, 2027, 2028):
        expected = 3_842.80 if year == 2025 else 0
        assert _daily_living(simulation, year) == pytest.approx(
            [expected] * 4, abs=0.05
        )
    # With no later assessment the award goes on.
    unchanged = Simulation(dataset=dataset)
    assert (_daily_living(unchanged, 2027) > 3_842.80).all()


def test_projected_years_hold_no_copy_of_an_activity_entry():
    names = [
        *(f"pip_{c}_{a}" for c, activities in ACTIVITIES.items() for a in activities),
        "pip_dl_activity_points",
        "pip_m_activity_points",
    ]
    assert set(names) <= YEAR_SPECIFIC_INPUTS


def test_an_export_names_the_earlier_categories_it_leaves_out():
    # The first two have an enhanced category for 2025. In 2026 someone else
    # gets one, with descriptor F, so the first two have the defaults there and
    # keep their award from 2025. A dataset for 2026 can't hold that.
    descriptors = ["A", "A", "NOT_GIVEN"]
    regions = ["LONDON", "SCOTLAND", "LONDON"]
    simulation = Simulation(
        dataset=_adults_dataset(2025, regions, pip_dl_preparing_food=descriptors)
    )
    enhanced = np.array(["ENHANCED", "NONE", "NONE"])
    simulation.set_input("pip_dl_category", 2025, enhanced)
    simulation.set_input("adp_daily_living_category", 2025, enhanced[[1, 0, 2]])
    standard = np.array(["NONE", "NONE", "STANDARD"])
    simulation.set_input("pip_dl_category", 2026, standard)
    simulation.set_input("adp_daily_living_category", 2026, np.array(["NONE"] * 3))
    simulation.set_input(
        "pip_dl_preparing_food", 2026, np.array(["NOT_GIVEN", "NOT_GIVEN", "F"])
    )
    # 114.60 x 52 and 76.70 x 52.
    assert _daily_living(simulation, 2026) == pytest.approx(
        [5_959.20, 5_959.20, 3_988.40], abs=0.05
    )
    with pytest.warns(InputLeftOutWarning) as caught:
        UKSingleYearDataset.from_simulation(simulation, fiscal_year=2026)
    message = " ".join(str(warning.message) for warning in caught)
    for name in ("pip_dl_category", "adp_daily_living_category"):
        assert f"{name} (2025)" in message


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


def _drawn_people(rng, number):
    """People with random entries of every kind for 2024 to 2026, defaults
    entered as such included."""
    choices = {
        "pip_dl_communicating_verbally": ["NOT_GIVEN", *"ABCDE"],
        "pip_dl_engaging_with_people": ["NOT_GIVEN", *"ABCD"],
        "pip_m_planning_and_following_journeys": ["NOT_GIVEN", *"ABCDEF"],
        "pip_m_moving_around": ["NOT_GIVEN", *"ABCDEF"],
    }
    for component in ("dl", "m"):
        for variable in (f"pip_{component}_activity_points", f"pip_{component}_points"):
            choices[variable] = [NOT_ASSESSED, 0, 7, 8, 11, 12]
        for variable in (f"pip_{component}_category", ADP_CATEGORY[component]):
            choices[variable] = ["NONE", "STANDARD", "ENHANCED"]
    people = {}
    for person in range(number):
        inputs = people[f"person_{person}"] = {}
        for variable, values in choices.items():
            for year in ("2024", "2025", "2026"):
                if rng.random() < 0.15:
                    value = values[rng.integers(len(values))]
                    inputs.setdefault(variable, {})[year] = value
    return people


def test_drawn_people_get_the_award_their_own_entries_give():
    people = _drawn_people(np.random.default_rng(1069), 160)
    regions = {name: ("LONDON", "SCOTLAND")[i % 2] for i, name in enumerate(people)}
    together = _simulation(people, regions)
    without = _simulation(
        {
            name: {
                variable: values
                for variable, values in inputs.items()
                if variable not in SCHEDULE and "activity_points" not in variable
            }
            for name, inputs in people.items()
        },
        regions,
    )
    alone = {
        name: _simulation({name: people[name]}, regions[name])
        for name in list(people)[:6]
    }
    checked = {"NONE": 0, "STANDARD": 0, "ENHANCED": 0}
    for component in ("dl", "m"):
        for year in (2024, 2025, 2026, 2027):
            paid = _paid(together, list(regions.values()), component, year)
            # What the model gives where nobody has activity evidence.
            plain = _paid(without, list(regions.values()), component, year)
            for number, (name, inputs) in enumerate(people.items()):
                region = regions[name]
                expected = _expected(inputs, region, component, year)
                case = (component, year, region, inputs)
                if expected is None:
                    assert paid[number] == plain[number], case
                    continue
                assert paid[number] == expected, case
                checked[expected] += 1
                if name in alone:
                    own = _paid(alone[name], [region], component, year)
                    assert own == [expected], case
            if component == "dl":
                enhanced = together.calculate("receives_enhanced_pip_dl", year)
                assert enhanced.tolist() == [
                    category == "ENHANCED" and _schedule(region, year) == "LONDON"
                    for category, region in zip(paid, regions.values())
                ]
    assert min(checked.values()) > 100, checked


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize(
    "given",
    [
        {},
        {"pip_dl_points": {"2026": 8}},
        {"pip_dl_category": {"2026": "STANDARD"}},
        # NOT_GIVEN entered as such, and a descriptor for a later year only.
        {
            "pip_dl_preparing_food": {"2026": "NOT_GIVEN"},
            "pip_m_moving_around": {"2025": "NOT_GIVEN"},
        },
        {
            "pip_dl_preparing_food": {"2027": "F"},
            "pip_m_moving_around": {"2027": "F"},
        },
    ],
)
def test_activity_points_are_not_worked_out_when_nobody_has_a_descriptor(region, given):
    simulation = _simulation({"person": given}, region)
    for variable in ("pip", "receives_enhanced_pip_dl", *ADP_CATEGORY.values()):
        simulation.calculate(variable.removesuffix("_category"), 2026)
    for component in ("dl", "m"):
        holder = simulation.get_holder(f"pip_{component}_activity_points")
        assert holder.get_known_periods() == []


def test_activity_points_count_from_the_year_they_are_entered_for():
    earlier = {"pip_dl_communicating_verbally": {"2024": "E"}}  # 12
    simulation = _simulation(
        {
            # Neither the 2024 descriptor nor the 2025 total is the latest.
            "a": {**earlier, "pip_dl_points": {"2025": 0}},
            "b": {"pip_dl_points": {"2025": 0}},
            "c": {"pip_dl_points": {"2025": 12}},
            # A descriptor for 2027 replaces the points for 2026.
            "d": {"pip_dl_communicating_verbally": {"2027": "E"}},
            # A total for the same year comes first.
            "e": {"pip_dl_points": {"2026": 0}},
        }
    )
    regions = ["LONDON"] * 5
    before = _paid(simulation, regions, "dl", 2026)
    assert before == ["NONE", "NONE", "ENHANCED", "NONE", "NONE"]
    simulation.set_input("pip_dl_activity_points", 2026, np.array([8, 8, -1, 8, 12]))
    assert _paid(simulation, regions, "dl", 2025) == [*before[:3], "NONE", "NONE"]
    standard = ["STANDARD", "STANDARD", "ENHANCED"]
    assert _paid(simulation, regions, "dl", 2026) == [*standard, "STANDARD", "NONE"]
    assert _paid(simulation, regions, "dl", 2027) == [*standard, "ENHANCED", "NONE"]
    # In 2027 nothing is entered, so the variable shows whose points carry on.
    # C has no descriptor and no activity points.
    points = simulation.calculate("pip_dl_activity_points", 2027)
    assert points.tolist() == [8, 8, NOT_ASSESSED, 12, 12]


def _abolish_activity_points():
    class abolish(Reform):
        def apply(self):
            gov = self.parameters.gov
            if "abolitions" not in gov.children:
                gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            name = "pip_dl_activity_points"
            gov.abolitions.add_child(
                name,
                Parameter(
                    f"gov.abolitions.{name}", data={"values": {"2015-01-01": True}}
                ),
            )

    return {"reform": abolish}


@pytest.mark.parametrize("how", ["neutralized", "abolished"])
def test_switched_off_activity_points_give_no_award(how):
    people = {
        "a": TWELVE_POINTS["dl"],
        "b": {"pip_dl_activity_points": {"2026": 12}},
        "c": {"pip_dl_category": {"2026": "STANDARD"}},
        "d": {"pip_dl_category": {"2026": "STANDARD"}, **TWELVE_POINTS["dl"]},
    }
    simulation = _simulation(
        people, **(_abolish_activity_points() if how == "abolished" else {})
    )
    if how == "neutralized":
        simulation.tax_benefit_system.neutralize_variable("pip_dl_activity_points")
    paid = _paid(simulation, ["LONDON"] * 4, "dl", 2026)
    assert paid == ["NONE", "NONE", "STANDARD", "STANDARD"]


def test_a_reforms_own_points_count_beside_points_entered_for_another():
    # The reform scores everyone 8. B's 12 points are entered, so they stand.
    # The engine doesn't run the reform's formula in a year with an entry.
    class eight_points(Reform):
        def apply(self):
            class pip_dl_activity_points(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 8.0)

            self.update_variable(pip_dl_activity_points)

    people = {
        "a": {},
        "b": {"pip_dl_activity_points": {"2026": 12}},
        "c": {"pip_dl_points": {"2025": 0}},
        "d": {"pip_dl_points": {"2026": 0}},
    }
    simulation = _simulation(people, reform=eight_points)
    paid = _paid(simulation, ["LONDON"] * 4, "dl", 2026)
    assert paid == ["STANDARD", "ENHANCED", "STANDARD", "NONE"]


def test_a_scenario_that_stores_the_points_it_read_changes_nothing():
    people = {
        "a": {
            "pip_dl_communicating_verbally": {"2024": "E"},
            "pip_dl_points": {"2025": 0},
        },
        "b": TWELVE_POINTS["dl"],
        "c": {"pip_dl_category": {"2026": "STANDARD"}},
    }
    simulation = _simulation(people)
    points = simulation.calculate("pip_dl_activity_points", 2026)
    set_model_value(simulation, "pip_dl_activity_points", 2026, np.array(points))
    paid = _paid(simulation, ["LONDON"] * 3, "dl", 2026)
    assert paid == ["NONE", "ENHANCED", "STANDARD"]


@pytest.mark.parametrize(
    "given",
    [
        {},
        {"pip_dl_points": {"2026": 8}},
        {"pip_dl_preparing_food": {"2026": "NOT_GIVEN"}},
        # Descriptors given only for a later year.
        {"pip_dl_preparing_food": {"2027": "F"}},
    ],
)
def test_no_descriptor_arrays_are_built_when_none_is_given(given):
    person = _simulation({"person": given}).populations["person"]
    assert latest_descriptors(person, period("2026"), "dl") == ({}, {})


@pytest.mark.parametrize("country", ["NORTHERN_IRELAND", "SCOTLAND"])
@pytest.mark.parametrize("theirs", [None, "STANDARD", "ENHANCED"])
@pytest.mark.parametrize(
    "entries, expected",
    [
        ({"pip_m_moving_around": "C"}, 200),  # 8 points, the standard rate
        ({"pip_m_moving_around": "B"}, 375),  # 4 points, no award
        ({"pip_m_moving_around": "E"}, 375),  # 12 points, the enhanced rate
        ({"pip_m_activity_points": 8}, 200),
        ({"pip_m_activity_points": 12}, 375),
        # The latest entry replaces an earlier one, of whatever kind.
        ({"pip_m_moving_around": {2024: "C"}}, 200),
        ({"pip_m_moving_around": {2024: "C"}, "pip_m_points": 12}, 375),
        ({"pip_m_moving_around": "E", "pip_m_points": {2024: 9}}, 375),
        ({"pip_m_moving_around": "B", "pip_m_category": {2024: "STANDARD"}}, 375),
        ({"pip_m_moving_around": "C", "pip_m_category": {2024: "ENHANCED"}}, 200),
        # Daily living descriptors say nothing about mobility.
        ({"pip_dl_communicating_verbally": "E"}, 375),
    ],
)
def test_descriptors_decide_an_unanswered_cars_duty(entries, expected, theirs, country):
    # A car that costs £375 in 2026-27, or £200 by the calculation kept for a
    # home with standard mobility. The other adult lives in another home.
    other = {"age": 42} | ({"pip_m_category": theirs} if theirs else {})
    people = {"driver": NO_CATEGORY | entries, "other": other}
    homes = [["driver"], ["other"]]
    assert duty(2026, people, country, homes) == [expected, 0]
    for answer, amount in [("YES", 187.50), ("NO", 375)]:
        people["driver"] = NO_CATEGORY | entries | {"car_ved_reduction": answer}
        assert duty(2026, people, country, homes) == pytest.approx([amount, 0])


def test_a_descriptor_is_held_for_its_own_year_and_the_award_goes_on():
    # D for engaging with other people scores 8, the standard rate.
    simulation = _simulation({"a": {"pip_dl_engaging_with_people": {"2025": "D"}}})
    for year, letter in [(2027, "NOT_GIVEN"), (2025, "D"), (2026, "NOT_GIVEN")]:
        assert list(simulation.calculate("pip_dl_engaging_with_people", year)) == [
            letter
        ]
        assert simulation.calculate("pip_dl_activity_points", year).tolist() == [8]
        assert list(simulation.calculate("pip_dl_category", year)) == ["STANDARD"]
