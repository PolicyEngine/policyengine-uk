"""School travel inputs read from a saved dataset, or given as list positions.

Every dataset here is made up. The household is a 12-year-old assessed on 15
June 2026, 2.5 miles from school on foot and 5 by road, with two nearer
suitable schools and targeted free school meals: eligible under Education Act
1996 Schedule 35B paragraph 11.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import YEAR_SPECIFIC_INPUTS

PREFIX = "school_travel_"
STATUS = PREFIX + "eligibility_status"
YES = "ELIGIBLE_IN_SUPPORTED_COMPONENT"
NO = "NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT"
INVALID = "INVALID_FACTS"

FACTS = {
    "assessment_date": pd.Timestamp("2026-06-15"),
    "verified_date_of_birth": pd.Timestamp("2014-01-15"),
    "assessment_territory": "ENGLAND",
    "assessment_context": "REGISTERED_SINGLE_NEW_ASSESSMENT",
    "compulsory_school_age": "YES",
    "qualifying_school": "YES",
    "nearer_school_arrangements": "YES",
    "suitable_boarding_arrangements": "NO",
    "walking_distance": 2.5,
    "road_distance": 5.0,
    "nearer_suitable_school_count": 2.0,
    "mobility_assessment": "ABLE_TO_WALK",
    "route_safety": "SAFE_ACCOMPANIED_ROUTE",
    "financial_basis": "TARGETED_FSM_512ZB4",
    "religion_or_belief_preference": "NO",
    "nearer_suitable_belief_school": "NO",
}


def _dataset(year, **facts):
    person = {
        "person_id": [1],
        "person_benunit_id": [1],
        "person_household_id": [1],
        "age": [12],
    }
    person |= {PREFIX + name: [value] for name, value in facts.items()}
    household = {
        "household_id": [1],
        "household_weight": [1.0],
        "region": ["LONDON"],
        "tenure_type": ["OWNED_OUTRIGHT"],
        "rent": [0.0],
        "council_tax": [0.0],
    }
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(household),
        fiscal_year=year,
    )


def _status(simulation, year):
    return list(np.asarray(simulation.calculate(STATUS, year)))


@pytest.mark.parametrize("saved_year", [2025, 2026])
def test_an_assessment_stays_in_the_year_it_was_saved_for(saved_year):
    simulation = Microsimulation(dataset=_dataset(saved_year, **FACTS))

    expected = {2025: "UNSUPPORTED_DATE", 2026: YES}[saved_year]
    assert _status(simulation, saved_year) == [expected]
    for year in range(saved_year + 1, 2029):
        later = "MISSING_FACTS" if year == 2026 else "UNSUPPORTED_DATE"
        assert _status(simulation, year) == [later]
        distance = simulation.calculate(PREFIX + "walking_distance", year)
        assert list(distance) == [-1]


def test_a_later_year_keeps_its_own_assessment():
    # The 2025 row has a date the model doesn't cover; 2026 has its own facts.
    earlier = FACTS | {"assessment_date": pd.Timestamp("2025-06-16")}
    dataset = UKMultiYearDataset(
        datasets=[_dataset(2025, **earlier), _dataset(2026, **FACTS)]
    )
    simulation = Microsimulation(dataset=dataset)
    assert _status(simulation, 2025) == ["UNSUPPORTED_DATE"]
    assert _status(simulation, 2026) == [YES]


def test_every_assessment_input_is_specific_to_its_year():
    assert {PREFIX + name for name in FACTS} <= YEAR_SPECIFIC_INPUTS


# 1.5 miles away, no nearer place and no low income: only a mobility or route
# problem would make this child eligible.
CLOSE = FACTS | {
    "walking_distance": 1.5,
    "road_distance": 1.5,
    "nearer_school_arrangements": "NO",
    "financial_basis": "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC",
}


@pytest.mark.parametrize("field", ["mobility_assessment", "route_safety"])
@pytest.mark.parametrize("position, expected", [(0, YES), (1, NO), (3, YES)])
def test_a_saved_position_keeps_its_meaning(tmp_path, field, position, expected):
    path = tmp_path / "saved.h5"
    _dataset(2026, **CLOSE | {field: position}).save(path)
    simulation = Microsimulation(dataset=UKSingleYearDataset(path))
    assert _status(simulation, 2026) == [expected]


@pytest.mark.parametrize("field", ["mobility_assessment", "route_safety"])
@pytest.mark.parametrize("position", [-1, 4, 65_536])
def test_a_saved_position_off_the_list_is_refused(tmp_path, field, position):
    path = tmp_path / "saved.h5"
    _dataset(2026, **CLOSE | {field: position}).save(path)
    with pytest.raises(ValueError, match=f"{field}.*positions run from 0 to 3"):
        Microsimulation(dataset=UKSingleYearDataset(path))


def test_another_inputs_saved_position_off_the_list_is_refused():
    dataset = _dataset(2026)
    dataset.person["gender"] = [-1]
    with pytest.raises(ValueError, match="stores \\[-1\\] for gender"):
        Microsimulation(dataset=dataset)


@pytest.mark.parametrize(
    "field",
    ["financial_basis", "compulsory_school_age", "assessment_context"],
)
def test_a_position_too_large_for_storage_is_invalid(field):
    # In 16 bits these would become positions 0, 1 and 0.
    people = {
        f"child_{i}": {PREFIX + k: {2026: _text(v)} for k, v in FACTS.items()}
        for i in range(4)
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"benunit": {"members": list(people)}},
            "households": {"household": {"members": list(people)}},
        }
    )
    assert _status(simulation, 2026) == [YES] * 4
    simulation.set_input(PREFIX + field, 2026, np.array([65_536, 65_537, -65_536, 0]))
    assert _status(simulation, 2026) == [INVALID] * 3 + [YES]


def _child(**facts):
    child = {PREFIX + k: {2026: _text(v)} for k, v in (FACTS | facts).items()}
    return Simulation(
        situation={
            "people": {"child": child},
            "benunits": {"benunit": {"members": ["child"]}},
            "households": {"household": {"members": ["child"]}},
        }
    )


CHOICES = [name for name, value in FACTS.items() if isinstance(value, str)]
BAD_CHOICES = [0.5, -0.5, 1.9, True, False, float("nan"), "0", "yes", "YES "]


@pytest.mark.parametrize("field", CHOICES)
def test_a_choice_that_is_not_on_the_list_is_refused_when_set(field):
    simulation = _child()
    for value in [*BAD_CHOICES, float("inf"), None, [0], pd.Timestamp("2026-06-15")]:
        as_object = np.empty(1, dtype=object)
        as_object[0] = value
        for values in ([value], np.array([value]), as_object):
            with pytest.raises((ValueError, TypeError)):
                simulation.set_input(PREFIX + field, 2026, values)
    # What was there before stays.
    assert _status(simulation, 2026) == [YES]


@pytest.mark.parametrize("field", CHOICES)
@pytest.mark.parametrize("value", BAD_CHOICES, ids=repr)
def test_a_choice_that_is_not_on_the_list_is_refused_in_a_dataset(
    tmp_path, field, value
):
    dataset = _dataset(2026, **FACTS | {field: value})
    with pytest.raises(ValueError):
        Microsimulation(dataset=dataset)
    path = tmp_path / "saved.h5"
    dataset.save(path)
    with pytest.raises(ValueError):
        Microsimulation(dataset=UKSingleYearDataset(path))


@pytest.mark.parametrize("field", CHOICES)
@pytest.mark.parametrize("value", BAD_CHOICES, ids=repr)
def test_a_choice_that_is_not_on_the_list_is_refused_in_a_data_frame(field, value):
    frame = Microsimulation(dataset=_dataset(2026, **FACTS)).to_input_dataframe()
    frame[f"{PREFIX}{field}__2026"] = [value]
    with pytest.raises(ValueError):
        Simulation(dataset=frame)


def test_a_data_frame_keeps_its_choices_and_dates():
    frame = Microsimulation(dataset=_dataset(2026, **FACTS)).to_input_dataframe()
    assert _status(Simulation(dataset=frame), 2026) == [YES]


def test_a_value_from_another_list_is_refused():
    # Position 0 is a yes on one list and targeted free school meals on another.
    simulation = _child()
    variables = simulation.tax_benefit_system.variables
    school = variables[PREFIX + "qualifying_school"].possible_values
    basis = PREFIX + "financial_basis"
    own = variables[basis].possible_values
    values = [school.YES, own.UNKNOWN]
    for given in (np.array(values[:1]), school.encode(np.array(["YES"]))):
        with pytest.raises(ValueError, match="must belong to SchoolTravelFinancial"):
            simulation.set_input(basis, 2026, given)
    for mixed in (values[::-1], [own.UNKNOWN, "UNKNOWN"], ["UNKNOWN", own.UNKNOWN]):
        with pytest.raises(ValueError, match="must belong to SchoolTravelFinancial"):
            own.encode(np.array(mixed, dtype=object))
    assert _status(simulation, 2026) == [YES]
    simulation.set_input(basis, 2026, np.array(values[1:]))
    assert _status(simulation, 2026) == ["MISSING_FACTS"]


def _text(value):
    return str(value.date()) if isinstance(value, pd.Timestamp) else value
