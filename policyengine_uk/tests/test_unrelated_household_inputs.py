"""An input given to one household leaves other households' results alone.

policyengine-core stores an input as one array, with the variable's default
for everyone it was not given for. Each test puts a household beside an
unrelated one that is given an input, and compares it with the same household
simulated alone or with amounts worked out by hand.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.supplied_inputs import is_supplied_input, supplied_input


def family(year, region="NORTH_EAST", **parent):
    """A parent, a partner and children of 17 and 8 renting privately."""
    return {
        "people": {
            "parent": {"age": 40, "employment_income": 24_000, **parent},
            "partner": {"age": 38, "employment_income": 13_000},
            "teenager": {"age": 17},
            "child": {"age": 8},
        },
        "benunits": {"family": {}},
        "household": {"region": region, "rent": 7_200, "council_tax": 1_400},
    }


def neighbour(benunit=None, household=None, **person):
    return {
        "people": {"neighbour": {"age": 45, **person}},
        "benunits": {"neighbour_family": benunit or {}},
        "household": {"region": "LONDON", **(household or {})},
    }


def simulate(year, *homes, **options):
    situation = {"people": {}, "benunits": {}, "households": {}}

    def dated(inputs):
        return {
            name: value if isinstance(value, dict) else {year: value}
            for name, value in inputs.items()
        }

    for number, home in enumerate(homes):
        members = list(home["people"])
        for name, inputs in home["people"].items():
            situation["people"][name] = dated(inputs)
        ((name, inputs),) = home["benunits"].items()
        situation["benunits"][name] = {"members": members, **dated(inputs)}
        situation["households"][f"home_{number}"] = {
            "members": members,
            **dated(home["household"]),
        }
    return Simulation(situation=situation, **options)


OUTPUTS = (
    "current_education",
    "child_benefit",
    "universal_credit",
    "income_tax",
    "national_insurance",
    "household_benefits",
    "household_tax",
    "household_net_income",
)


def assert_same_first_home(alone, beside, year, outputs=OUTPUTS):
    for name in outputs:
        expected = np.asarray(alone.calculate(name, year))
        actual = np.asarray(beside.calculate(name, year))[: len(expected)]
        if expected.dtype.kind == "f":
            assert actual == pytest.approx(expected, abs=0.01), name
        else:
            assert (actual == expected).all(), name


def test_neighbours_course_leaves_child_benefit_alone():
    # The 17-year-old is at school by age. 2026-27: £27.05 a week for the
    # eldest child and £17.90 for the other, for 52 weeks.
    simulation = simulate(2026, family(2026), neighbour(current_education="TERTIARY"))
    assert simulation.calculate("child_benefit", 2026).tolist() == pytest.approx(
        [(27.05 + 17.90) * 52, 0], abs=0.01
    )
    assert simulation.calculate("current_education", 2026).tolist() == [
        "NOT_IN_EDUCATION",
        "NOT_IN_EDUCATION",
        "POST_SECONDARY",
        "PRIMARY",
        "TERTIARY",
    ]


def test_an_earlier_enrolment_next_door_leaves_school_age_alone():
    # In primary school at 8 this year, not the stage of the year next door
    # was given.
    home = family(2026)
    home["people"]["child"] = {"age": {2024: 6, 2026: 8}}
    simulation = simulate(2026, home, neighbour(current_education={2024: "TERTIARY"}))
    assert simulation.calculate("current_education", 2026)[3:].tolist() == [
        "PRIMARY",
        "TERTIARY",
    ]


def test_neighbours_health_input_leaves_the_health_element_alone():
    # An existing claimant's health element is £429.80 a month in 2026-27.
    ill = family(2026, is_disabled_for_benefits=True)
    simulation = simulate(2026, ill, neighbour(uc_limited_capability_for_WRA=False))
    assert simulation.calculate("uc_LCWRA_element", 2026).tolist() == pytest.approx(
        [429.80 * 12, 0], abs=0.01
    )


GIVEN = {
    "zero tax": dict(income_tax=0),
    "negative tax": dict(income_tax=-500),
    "allowance": dict(personal_allowance=1_000),
    "study": dict(current_education="TERTIARY", in_HE=True),
    "false flag": dict(is_disabled_for_benefits=False),
    "family total": dict(benunit=dict(universal_credit=100, child_benefit=0)),
    "household total": dict(household=dict(household_benefits=0, council_tax_band="H")),
}


@pytest.mark.parametrize("year", [2015, 2019, 2023, 2026])
@pytest.mark.parametrize(
    "region", ["NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
)
def test_first_home_is_the_same_beside_every_neighbour(year, region):
    home = family(year, region)
    alone = simulate(year, home)
    everything = {}
    for given in GIVEN.values():
        everything.update(given)
    assert_same_first_home(alone, simulate(year, home, neighbour(**everything)), year)


@pytest.mark.parametrize("given", GIVEN.values(), ids=GIVEN)
def test_first_home_is_the_same_beside_one_input(given):
    home = family(2026)
    assert_same_first_home(
        simulate(2026, home), simulate(2026, home, neighbour(**given)), 2026
    )


def test_neighbour_keeps_the_entered_value():
    simulation = simulate(2026, family(2026), neighbour(income_tax=-500))
    # (£24,000 - £12,570) x 20% for the parent and (£13,000 - £12,570) x 20%
    # for the partner.
    assert simulation.calculate("income_tax", 2026).tolist() == pytest.approx(
        [2_286, 86, 0, 0, -500]
    )
    assert simulation.calculate("tax", 2026)[4] == pytest.approx(-500)


def test_someone_left_out_in_the_same_household_keeps_the_default():
    # As for the household simulated alone: the partner has no entered
    # allowance, so it is nil.
    home = family(2026, personal_allowance=12_570)
    alone = simulate(2026, home).calculate("personal_allowance", 2026)
    beside = simulate(2026, home, neighbour()).calculate("personal_allowance", 2026)
    assert alone.tolist() == [12_570, 0, 0, 0]
    assert beside.tolist() == [12_570, 0, 0, 0, 12_570]


def test_an_earlier_years_input_still_carries_forward():
    # care_hours is carried unchanged; a later year given only to the
    # neighbour does not reset the parent's.
    home = family(2026, care_hours={2025: 35})
    simulation = simulate(2026, home, neighbour(care_hours={2026: 10}))
    assert simulation.calculate("care_hours", 2026).tolist() == [35, 0, 0, 0, 10]
    assert simulation.calculate("care_hours", 2027).tolist() == [35, 0, 0, 0, 10]


@pytest.mark.parametrize("amount", ["employment_income", "capital_gains"])
def test_a_later_year_given_to_the_neighbour_keeps_uprated_income(amount):
    # Both are moved to another variable as the simulation is built.
    home = family(2026)
    home["people"]["parent"] = {"age": 40, amount: {2025: 30_000}}
    home["people"]["partner"] = {"age": 38}
    alone = simulate(2026, home)
    beside = simulate(2026, home, neighbour(**{amount: 20_000}))
    assert alone.calculate(amount, 2026)[0] > 30_000
    assert_same_first_home(alone, beside, 2026, (amount, "income_tax"))
    assert_same_first_home(alone, beside, 2027, (amount,))
    assert beside.calculate(amount, 2026)[4] == pytest.approx(20_000)


@pytest.mark.parametrize(
    "given, moved_to",
    [
        ("employment_income", "employment_income_before_lsr"),
        ("bus_fare_spending", "bus_fare_spending_reported"),
        ("capital_gains", "capital_gains_before_response"),
    ],
)
def test_an_input_moved_to_another_keeps_what_the_first_home_gave_it(given, moved_to):
    def give(name, amount):
        home = neighbour()
        entity = "household" if name.startswith("bus") else "people"
        inputs = home[entity] if entity == "household" else home[entity]["neighbour"]
        inputs[name] = amount
        return home

    second = give(given, 20_000)
    second["people"] = {"other": second["people"]["neighbour"]}
    second["benunits"] = {"other_family": {}}
    simulation = simulate(2026, give(moved_to, 30_000), second)
    assert simulation.calculate(moved_to, 2026).tolist() == [30_000, 20_000]


@pytest.mark.parametrize("year", [2021, 2022, 2024, 2026])
def test_a_reported_pension_survives_beside_someone_with_none(year):
    # state_pension_reported reads its own previous year from 2022, back to
    # no input at all for the neighbour.
    pensioner = neighbour(state_pension_reported=7_000)
    pensioner["people"]["neighbour"]["age"] = 70
    simulation = simulate(year, pensioner, family(year))
    for _ in range(2):
        for name in ("state_pension", "state_pension_reported"):
            assert simulation.calculate(name, year).tolist() == pytest.approx(
                [7_000, 0, 0, 0, 0], abs=0.01
            )


def test_a_neighbour_given_every_year_leaves_a_single_early_input():
    # More years than core allows a variable to look back through itself.
    years = range(2010, 2027)
    simulation = simulate(
        2026,
        neighbour(care_hours={2010: 35}, dla_sc_category={2011: "HIGHER"}),
        {
            **family(2026),
            "people": {
                "parent": {
                    "age": 40,
                    "care_hours": {year: 10 for year in years},
                    "dla_sc_category": {year: "LOWER" for year in years},
                },
            },
        },
    )
    assert simulation.calculate("care_hours", 2026).tolist() == [35, 10]
    assert simulation.calculate("care_hours", 2030).tolist() == [35, 10]
    assert simulation.calculate("dla_sc_category", 2026).tolist() == ["HIGHER", "LOWER"]


def test_two_neighbours_given_different_inputs():
    home = family(2026)
    second = neighbour(personal_allowance=0)
    second["people"] = {"other": second["people"]["neighbour"]}
    second["benunits"] = {"other_family": {}}
    simulation = simulate(2026, home, neighbour(income_tax=100), second)
    assert_same_first_home(simulate(2026, home), simulation, 2026)
    assert simulation.calculate("income_tax", 2026)[4] == 100
    assert simulation.calculate("personal_allowance", 2026)[4:].tolist() == [12_570, 0]


def test_a_reform_reaches_the_household_given_nothing():
    reform = {
        "gov.hmrc.income_tax.allowances.personal_allowance.amount": {
            "2026-01-01.2026-12-31": 10_000
        }
    }
    simulation = simulate(
        2026, family(2026), neighbour(personal_allowance=1_000), reform=reform
    )
    assert simulation.calculate("personal_allowance", 2026).tolist() == [
        10_000,
        10_000,
        10_000,
        10_000,
        1_000,
    ]
    # (£24,000 - £10,000) x 20%.
    assert simulation.calculate("income_tax", 2026)[0] == pytest.approx(2_800)


@pytest.mark.parametrize("copy", ["clone", "branch", "itself"])
def test_a_later_input_recalculates_the_filled_rows(copy):
    simulation = simulate(2026, family(2026), neighbour(net_income=5_000))
    assert simulation.calculate("net_income", 2026)[0] == pytest.approx(24_000)
    changed = {
        "clone": simulation.clone,
        "branch": lambda: simulation.get_branch("raise"),
        "itself": lambda: simulation,
    }[copy]()
    changed.set_input("employment_income_before_lsr", 2026, [30_000, 13_000, 0, 0, 0])
    assert changed.calculate("net_income", 2026).tolist() == pytest.approx(
        [30_000, 13_000, 0, 0, 5_000]
    )
    if copy != "itself":
        assert simulation.calculate("net_income", 2026)[0] == pytest.approx(24_000)


def test_an_earlier_years_input_set_later_reaches_the_filled_row():
    simulation = simulate(2026, family(2026), neighbour(care_hours=10))
    assert simulation.calculate("care_hours", 2026).tolist() == [0, 0, 0, 0, 10]
    simulation.set_input("care_hours", 2025, [35, 0, 0, 0, 0])
    assert simulation.calculate("care_hours", 2026).tolist() == [35, 0, 0, 0, 10]
    assert simulation.calculate("is_carer_for_benefits", 2026)[0]


def test_an_array_set_later_covers_everyone():
    simulation = simulate(2026, family(2026), neighbour(income_tax=100))
    simulation.set_input("income_tax", 2026, [0, 0, 0, 0, 100])
    assert simulation.calculate("income_tax", 2026).tolist() == [0, 0, 0, 0, 100]


def test_the_entered_value_still_counts_as_supplied():
    simulation = simulate(2026, family(2026), neighbour(net_income=5_000))
    person = simulation.populations["person"]
    period = simulation.get_holder("net_income").get_known_periods()[0]
    value = simulation.calculate("net_income", 2026)
    assert is_supplied_input(person, "net_income", period, value)
    assert supplied_input(person, "net_income", period)[4] == 5_000
    value = value.copy()
    value[4] = 1
    assert not is_supplied_input(person, "net_income", period, value)


def test_traced_and_monthly_calculations():
    simulation = simulate(
        2026, family(2026), neighbour(ni_class_1_employee={"2026-06": 7}), trace=True
    )
    # One month: (£2,000 - £1,048) x 8%.
    assert simulation.calculate("ni_class_1_employee", "2026-06").tolist() == (
        pytest.approx(
            [(2_000 - 1_047.5) * 0.08, (13_000 / 12 - 1_047.5) * 0.08, 0, 0, 7],
            abs=0.05,
        )
    )


def test_axes_repeat_the_record():
    situation = {
        "people": {
            "a": {"age": {2026: 40}},
            "b": {"age": {2026: 40}, "personal_allowance": {2026: 5}},
        },
        "benunits": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "axes": [
            [
                {
                    "name": "employment_income",
                    "count": 3,
                    "min": 0,
                    "max": 2,
                    "period": 2026,
                }
            ]
        ],
    }
    allowance = Simulation(situation=situation).calculate("personal_allowance", 2026)
    assert allowance.tolist() == [12_570, 5] * 3


@pytest.mark.parametrize(
    "variable, first, second, read, growth",
    [
        ("care_hours", {2026: 35}, {"2026-06": 10}, 2027, 1),
        ("care_hours", {2025: 35}, {"year:2025:2": 10}, 2026, 1),
        ("personal_allowance", {2026: 500}, {"month:2026-01:12": 35}, 2026, 1),
        ("personal_allowance", {"month:2026-01:12": 500}, {2026: 35}, 2026, 1),
    ],
)
def test_another_spelling_of_the_year_next_door(variable, first, second, read, growth):
    home = neighbour(**{variable: first})
    home["people"] = {"first": home["people"]["neighbour"]}
    home["benunits"] = {"first_family": {}}
    simulation = simulate(2026, home, neighbour(**{variable: second}))
    assert simulation.calculate(variable, read)[0] == pytest.approx(
        first[next(iter(first))] * growth
    )


MONTHS = [f"2026-{month:02d}" for month in range(1, 13)]


def one_adult(name, household=None, **person):
    return {
        "people": {name: {"age": 40, **person}},
        "benunits": {f"{name}_family": {}},
        "household": household or {},
    }


@pytest.mark.parametrize(
    "next_door",
    [
        {"2026-03": 10},
        {"month:2026-03:3": 30},
        # On main this raised an error: all twelve months were already set.
        dict.fromkeys(MONTHS, 10),
        {2025: 600},
    ],
    ids=["a month", "a quarter", "every month", "another year"],
)
def test_a_years_energy_use_is_shared_over_its_own_months(next_door):
    # £1,200 a year is 100 a month, and True for the year is True all year.
    simulation = simulate(
        2026,
        one_adult(
            "first",
            {"electricity_consumption_kwh": 1_200},
            school_meals_registered_pupil=True,
        ),
        one_adult(
            "second",
            {"electricity_consumption_kwh": next_door},
            school_meals_registered_pupil={when: False for when in next_door},
        ),
    )
    for month in MONTHS:
        assert simulation.calculate("electricity_consumption_kwh", month)[0] == 100
        assert simulation.calculate("school_meals_registered_pupil", month)[0]


def test_each_household_keeps_the_months_it_gave():
    simulation = simulate(
        2026,
        one_adult("first", ni_class_1_employee={"2026-03": 60, 2026: 1_160}),
        one_adult("second", ni_class_1_employee={"2026-05": 10, 2026: 120}),
        one_adult("third", ni_class_1_employee={"2026-05": 7}),
    )
    paid = np.array(
        [simulation.calculate("ni_class_1_employee", month) for month in MONTHS]
    ).T
    # What is left of each year is shared over the other eleven months.
    assert paid[0].tolist() == [100, 100, 60] + [100] * 9
    assert paid[1].tolist() == [10] * 12
    assert paid[2].tolist() == [0] * 4 + [7] + [0] * 7


@pytest.mark.parametrize("next_door", [{2025: 10}, {2026: 10}, {"2026-06": 10}])
def test_two_years_given_at_once_keep_both_years(next_door):
    # care_hours has no formula and is carried forward unchanged.
    simulation = simulate(
        2026,
        one_adult("first", care_hours={"year:2025:2": 35}),
        one_adult("second", care_hours=next_door),
    )
    for year in (2025, 2026, 2027):
        assert simulation.calculate("care_hours", year)[0] == 35


def test_a_monthly_marker_is_kept_in_every_month():
    # -1 means the use isn't known; core spreads a year's array over months.
    first = neighbour()
    first["people"] = {"first": first["people"]["neighbour"]}
    first["benunits"] = {"first_family": {}}
    second = neighbour(household={"electricity_consumption_kwh": 1_200})
    simulation = simulate(2022, first, second)
    for month in ("2022-01", "2022-06", "2022-12"):
        assert simulation.calculate("electricity_consumption_kwh", month).tolist() == (
            pytest.approx([-1, 100])
        )


@pytest.mark.parametrize("listed_household", [True, False])
def test_someone_listed_in_no_family_does_not_get_the_neighbours_award(
    listed_household,
):
    situation = {
        "people": {name: {"age": {2026: 40}} for name in "ab"},
        "benunits": {"a": {"members": ["a"], "universal_credit": {2026: 100}}},
        "households": {"a": {"members": ["a"], "rent": {2026: 6_000}}},
    }
    if listed_household:
        situation["households"]["b"] = {"members": ["b"]}
    simulation = Simulation(situation=situation)
    # The single standard allowance of £424.90 a month.
    assert simulation.calculate("universal_credit", 2026).tolist() == pytest.approx(
        [100, 424.90 * 12], abs=0.05
    )
    assert simulation.calculate("rent", 2026).tolist() == [6_000, 0]


@pytest.mark.parametrize("empty_first", [True, False])
@pytest.mark.parametrize("nobody", [{"members": []}, {}])
def test_an_empty_home_is_not_given_to_somebody_listed_nowhere(empty_first, nobody):
    empty = {
        "benunits": {"empty": {**nobody, "universal_credit": {2026: 0}}},
        "households": {"empty": {**nobody, "council_tax": {2026: 1_650}}},
    }
    lived_in = {
        "benunits": {"a": {"members": ["a"], "universal_credit": {2026: 0}}},
        "households": {"a": {"members": ["a"], "council_tax": {2026: 1_200}}},
    }
    order = (empty, lived_in) if empty_first else (lived_in, empty)
    simulation = Simulation(
        situation={
            "people": {
                "a": {"age": {2026: 40}, "employment_income": {2026: 60_000}},
                "b": {"age": {2026: 35}},
            },
            **{kind: {**order[0][kind], **order[1][kind]} for kind in empty},
        }
    )
    values = {
        name: simulation.calculate(name, 2026, map_to="person").tolist()
        for name in ("council_tax", "universal_credit")
    }
    assert values["council_tax"] == [1_200, 0]
    # The single standard allowance of £424.90 a month.
    assert values["universal_credit"] == pytest.approx([0, 424.90 * 12], abs=0.05)


@pytest.mark.parametrize("listed", ["one home", "two homes"])
def test_someone_listed_in_no_household_pays_nobody_elses_rent(listed):
    # Core repeats the first home's rent for them, or stops with an error
    # where two homes are listed.
    situation = {"people": {name: {"age": {2026: 40}} for name in "abc"}}
    if listed == "one home":
        situation["household"] = {"members": ["a", "b"], "rent": {2026: 6_000}}
        expected = [6_000, 6_000, 0]
    else:
        situation["households"] = {
            "one": {"members": ["a"], "rent": {2026: 6_000}},
            "two": {"members": ["b"], "rent": {2026: 7_000}},
        }
        expected = [6_000, 7_000, 0]
    simulation = Simulation(situation=situation)
    assert simulation.calculate("rent", 2026, map_to="person").tolist() == expected


def test_an_exported_simulation_reloads_the_same():
    inputs = {
        "first": dict(employment_income={2026: 24_000}, care_hours={2025: 35}),
        "second": dict(
            personal_allowance={2026: 1_000},
            care_hours={2026: 10},
            current_education={2026: "TERTIARY"},
        ),
    }
    years = (2025, 2026)

    def every(value):
        return dict.fromkeys(years, value)

    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, (name, given) in enumerate(inputs.items(), start=1):
        situation["people"][name] = {
            "age": every(40),
            "person_id": every(number),
            "person_benunit_id": every(number),
            "person_household_id": every(number),
            **given,
        }
        situation["benunits"][name] = {"members": [name], "benunit_id": every(number)}
        situation["households"][name] = {
            "members": [name],
            "household_id": every(number),
            "household_weight": every(1),
        }
    names = ("personal_allowance", "care_hours", "current_education", "income_tax")
    original = Simulation(situation=situation)
    exported = Simulation(situation=situation)
    frame = exported.to_input_dataframe()
    assert frame["care_hours__2026"].tolist() == [35, 10]
    reloaded = Simulation(dataset=frame)
    for name in names:
        assert (
            np.asarray(reloaded.calculate(name, 2026)).tolist()
            == np.asarray(original.calculate(name, 2026)).tolist()
        ), name
    # (£24,000 - £12,570) x 20%.
    assert reloaded.calculate("income_tax", 2026)[0] == pytest.approx(2_286)


def test_a_simulation_built_from_the_snapshot_works_the_same_rows_out():
    # Simulation.dataset holds a situation's inputs for 2025 as whole columns.
    def dated(inputs):
        return {name: {2025: value} for name, value in inputs.items()}

    homes = [
        {
            "parent": dict(age=40, employment_income=24_000, person_id=1),
            "teenager": dict(age=17, person_id=2),
        },
        {
            "neighbour": dict(
                age=40,
                personal_allowance=1_000,
                current_education="TERTIARY",
                person_id=3,
            )
        },
    ]
    situation = {"people": {}, "benunits": {}, "households": {}}
    for number, people in enumerate(homes, start=1):
        for name, inputs in people.items():
            ids = dict(person_benunit_id=number, person_household_id=number)
            situation["people"][name] = dated({**inputs, **ids})
        situation["benunits"][f"family_{number}"] = {
            "members": list(people),
            **dated(dict(benunit_id=number)),
        }
        situation["households"][f"home_{number}"] = {
            "members": list(people),
            **dated(
                dict(
                    household_id=number,
                    household_weight=1,
                    region="WALES",
                    tenure_type="OWNED_OUTRIGHT",
                    council_tax=1_500,
                    rent=0,
                )
            ),
        }
    simulation = Simulation(situation=situation)
    rebuilt = Simulation(dataset=simulation.dataset)
    for each in (simulation, rebuilt):
        # (£24,000 - £12,570) x 20%, and £26.05 a week for the 17-year-old.
        assert each.calculate("income_tax", 2025).tolist() == [2_286, 0, 0]
        assert each.calculate("personal_allowance", 2025).tolist() == [
            12_570,
            12_570,
            1_000,
        ]
        assert each.calculate("child_benefit", 2025)[0] == pytest.approx(
            26.05 * 52, abs=0.01
        )


def test_receipts_dated_to_one_year_are_not_paid_again_beside_a_neighbour():
    # Six instalments in 2025 and 20 weeks in 2025 pay nothing in 2026.
    def widowed(year, number):
        home = neighbour(
            bsp_add_calculated_award={2026: True},
            bsp_standard_instalments={year: 6},
            bsp_higher_instalments={year: 0},
            bsp_instalments_received_before_year={year: 0},
            ema_weekly_award={2026: 40},
            ema_payable_weeks={year: 20},
        )
        home["people"] = {f"person_{number}": home["people"]["neighbour"]}
        home["benunits"] = {f"family_{number}": {}}
        return home

    simulation = simulate(2026, widowed(2025, 1), widowed(2026, 2))
    # Six standard payments of £100 and 20 weeks of £40.
    assert simulation.calculate("bsp_calculated_monthly_payments", 2026).tolist() == [
        0,
        600,
    ]
    assert simulation.calculate("education_maintenance_allowance", 2026).tolist() == [
        0,
        800,
    ]


@pytest.mark.parametrize("given", ["income_tax", "winter_fuel_payment_eligible"])
@pytest.mark.parametrize("reform", [None, "full transfer"])
def test_landlords_choice_beside_someone_given_a_tax_or_payment(given, reform):
    couple = {
        "people": {
            "landlord": dict(
                age=45,
                employment_income=4_000,
                property_income=900,
                property_finance_costs=40_000,
                savings_interest_income=3_000,
            ),
            "spouse": dict(age=45, employment_income=4_000),
        },
        "benunits": {"couple": {}},
        "household": {"region": "WALES"},
    }
    prefix = "gov.contrib.cps.marriage_tax_reforms.expanded_ma."
    options = {}
    if reform:
        options["reform"] = {
            prefix + "remove_income_condition": {"2026-01-01.2026-12-31": True},
            prefix + "ma_rate": {"2026-01-01.2026-12-31": 1},
        }
    alone = simulate(2026, couple, **options)
    value = 0 if given == "income_tax" else False
    beside = simulate(2026, couple, neighbour(age=70, **{given: value}), **options)
    outputs = ("uses_property_allowance", "income_tax", "household_net_income")
    assert_same_first_home(alone, beside, 2026, outputs)


@pytest.mark.parametrize("position", [0, 2], ids=["first", "last"])
@pytest.mark.parametrize("month", ["2026-01", "2026-05", "2026-12"])
def test_one_month_beside_years_with_different_months(position, month):
    from policyengine_core.periods import period as period_

    from policyengine_uk.utils.unrelated_inputs import unrelated_rows

    payment = "ni_class_1_employee"
    flag = "school_meals_registered_pupil"
    single = one_adult("single", **{payment: {month: 7}, flag: {month: True}})
    homes = [
        one_adult(
            "march", **{payment: {"2026-03": 60, 2026: 1160}, flag: {2026: False}}
        ),
        one_adult("july", **{payment: {"2026-07": 10, 2026: 120}, flag: {2026: True}}),
    ]
    homes.insert(position, single)
    alone = simulate(2026, single)
    mixed = simulate(2026, *homes)
    for when in MONTHS:
        # A flag may carry forward, but that does not make it a new entry.
        for name in (payment, flag):
            missing = unrelated_rows(mixed.get_holder(name), period_(when), "default")
            assert bool(missing is not None and missing[position]) == (when != month)
        assert mixed.calculate(flag, when)[position] == alone.calculate(flag, when)[0]
        assert mixed.calculate(payment, when)[position] == pytest.approx(
            7 if when == month else 0, abs=0.01
        )
