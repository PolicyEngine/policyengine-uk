"""School travel inputs read from a saved dataset, or given as list positions.

Every dataset here is made up. The household is a 12-year-old assessed on 15
June 2026, 2.5 miles from school on foot and 5 by road, with two nearer
suitable schools and targeted free school meals: eligible under Education Act
1996 Schedule 35B paragraph 11.
"""

from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.errors import SituationParsingError, VariableNotFoundError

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
    simulation = _children(*[FACTS] * 4)
    assert _status(simulation, 2026) == [YES] * 4
    simulation.set_input(PREFIX + field, 2026, np.array([65_536, 65_537, -65_536, 0]))
    assert _status(simulation, 2026) == [INVALID] * 3 + [YES]


def _children(*children, dates_as_text=True):
    people = {
        f"child_{i}": {
            PREFIX + k: {2026: _text(v) if dates_as_text else v}
            for k, v in facts.items()
        }
        for i, facts in enumerate(children)
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {"benunit": {"members": list(people)}},
            "households": {"household": {"members": list(people)}},
        }
    )


def _child():
    return _children(FACTS)


CHOICES = [name for name, value in FACTS.items() if isinstance(value, str)]
BAD_CHOICES = [0.5, -0.5, 1.9, True, False, float("nan"), "0", "yes", "YES "]


def test_a_choice_that_is_not_on_the_list_is_refused_when_set():
    simulation = _child()
    for field in CHOICES:
        for value in [
            *BAD_CHOICES,
            float("inf"),
            None,
            [0],
            pd.Timestamp("2026-06-15"),
        ]:
            as_object = np.empty(1, dtype=object)
            as_object[0] = value
            for values in ([value], np.array([value]), as_object):
                with pytest.raises((ValueError, TypeError)):
                    simulation.set_input(PREFIX + field, 2026, values)
        # Positions given as decimals are refused, even a whole one.
        with pytest.raises(ValueError):
            simulation.set_input(PREFIX + field, 2026, np.array([0.0]))
    # What was there before stays.
    assert _status(simulation, 2026) == [YES]


ROUTES = ["set", "frame", "dataset", "saved"]


@lru_cache
def _frame():
    return Microsimulation(dataset=_dataset(2026, **FACTS)).to_input_dataframe()


@pytest.fixture(scope="module", autouse=True)
def release_the_frame():
    yield
    _frame.cache_clear()


def _given(route, tmp_path, **facts):
    """The child of FACTS with some facts changed by one of the ways in."""
    if route == "set":
        simulation = _child()
        for field, value in facts.items():
            simulation.set_input(PREFIX + field, 2026, [value])
        return simulation
    if route == "frame":
        frame = _frame().copy()
        for field, value in facts.items():
            frame[f"{PREFIX}{field}__2026"] = [value]
        return Simulation(dataset=frame)
    dataset = _dataset(2026, **FACTS | facts)
    if route == "saved":
        dataset.save(tmp_path / "saved.h5")
        dataset = UKSingleYearDataset(tmp_path / "saved.h5")
    return Microsimulation(dataset=dataset)


@pytest.mark.parametrize("route", ROUTES[1:])
@pytest.mark.parametrize(
    "field, value",
    [("financial_basis", value) for value in BAD_CHOICES]
    + [(field, 0.5) for field in CHOICES if field != "financial_basis"],
)
def test_a_choice_that_is_not_on_the_list_is_refused_when_loaded(
    tmp_path, route, field, value
):
    with pytest.raises(ValueError):
        _given(route, tmp_path, **{field: value})


@pytest.mark.parametrize("route", ROUTES)
def test_the_facts_are_kept_on_every_way_in(tmp_path, route):
    assert _status(_given(route, tmp_path), 2026) == [YES]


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


def test_true_beside_a_position_is_refused():
    # numpy makes the list [True, 0] into [1, 0].
    people = _children(FACTS, FACTS)
    for field in CHOICES:
        for values in ([True, 0], (0, False), [np.True_, 1]):
            with pytest.raises(ValueError, match=f"{field} takes a name or a position"):
                people.set_input(PREFIX + field, 2026, values)
    assert _status(people, 2026) == [YES] * 2


DATES = ["assessment_date", "verified_date_of_birth"]
MEASURES = ["walking_distance", "road_distance", "nearer_suitable_school_count"]


@pytest.mark.parametrize("route", ROUTES)
def test_the_day_of_the_eleventh_birthday_decides(tmp_path, route):
    # Two nearer schools open the secondary route only from the birthday.
    for assessed, born, expected in (
        ("2026-06-14", "2015-06-15", NO),
        ("2026-06-15", "2015-06-15", YES),
        ("2026-06-15", "2015-06-16", NO),
        ("2026-06", "2015-06-15", None),
        ("2026-06-15", "2015-06", None),
    ):
        dates = dict(zip(DATES, (assessed, born)))
        if expected is None:
            with pytest.raises(ValueError, match="Give the year, month and day"):
                _given(route, tmp_path, **dates)
        else:
            assert _status(_given(route, tmp_path, **dates), 2026) == [expected]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "field, value",
    [
        (DATES[0], "2026"),
        (DATES[1], "today"),
        (DATES[0], "2026-02-29"),
        (DATES[1], " 2014-01-15"),
        (DATES[0], 2026),
        (DATES[1], 20140115.0),
        (DATES[0], True),
        (DATES[1], pd.Timestamp("2014-01-15 10:00")),
    ],
)
def test_a_date_without_a_full_day_is_refused_on_every_way_in(
    tmp_path, route, field, value
):
    with pytest.raises(ValueError, match=f"{field}. Give the year, month and day"):
        _given(route, tmp_path, **{field: value})


@pytest.mark.parametrize("field", DATES)
def test_an_array_of_months_or_bytes_is_checked_too(field):
    simulation = _child()
    for values in (
        np.array(["2026-06"], dtype="datetime64[M]"),
        np.array(["2026"], dtype="datetime64[Y]"),
        np.array([b"2026-06"]),
        np.array([20_000]),
        np.datetime64("2026-06"),
        "2026-06",
        [["2026-06-15"]],
    ):
        with pytest.raises(ValueError, match="Give the year, month and day"):
            simulation.set_input(PREFIX + field, 2026, values)
    assert _status(simulation, 2026) == [YES]
    day = _text(FACTS[field])
    for values in (
        np.array([day], dtype="datetime64[D]"),
        np.array([day], dtype="datetime64[ns]"),
        np.array([day.encode()]),
        pd.Series([pd.Timestamp(day)]),
        [date.fromisoformat(day)],
        day,
    ):
        simulation.set_input(PREFIX + field, 2026, values)
        assert _status(simulation, 2026) == [YES]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("field", DATES)
def test_a_missing_date_is_a_missing_fact_on_every_way_in(tmp_path, route, field):
    for value in ("0001-01-01", pd.NaT, None, pd.NA):
        simulation = _given(route, tmp_path, **{field: value})
        assert _status(simulation, 2026) == ["MISSING_FACTS"]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("field", MEASURES)
def test_a_measurement_that_is_not_a_number_is_refused_on_every_way_in(
    tmp_path, route, field
):
    for value in (True, "two", pd.Timestamp("2026-06-15")):
        with pytest.raises(ValueError, match=f"{field}. Give one number"):
            _given(route, tmp_path, **{field: value})


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "field, value", zip(MEASURES, map(float, ("nan", "inf", "-inf")))
)
def test_a_measurement_that_is_not_finite_gets_no_firm_answer(
    tmp_path, route, field, value
):
    try:
        simulation = _given(route, tmp_path, **{field: value})
    except ValueError:
        return
    assert _status(simulation, 2026) == [INVALID]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("field", ["qualifying_school", "walking_distance"])
def test_a_null_choice_or_distance_is_refused_outside_a_household(
    tmp_path, route, field
):
    for value in (None, float("nan")):
        with pytest.raises((ValueError, TypeError)):
            _given(route, tmp_path, **{field: value})


def test_setting_an_input_that_a_reform_removed_says_so():
    simulation = _child()
    del simulation.tax_benefit_system.variables[PREFIX + "walking_distance"]
    with pytest.raises(VariableNotFoundError):
        simulation.set_input(PREFIX + "walking_distance", 2026, [2.5])


def test_true_beside_a_distance_is_refused():
    people = _children(FACTS, FACTS)
    for field in MEASURES:
        for values in ([True, 2.5], (2.5, False), np.array([2.5, True], dtype=object)):
            with pytest.raises(ValueError, match=f"{field}. Give one number"):
                people.set_input(PREFIX + field, 2026, values)
        people.set_input(PREFIX + field, 2026, [str(FACTS[field]), FACTS[field]])
        assert _status(people, 2026) == [YES] * 2


def test_a_child_without_facts_stays_missing_beside_another(tmp_path):
    # The first child has the facts, the second none, and the third a date in
    # 2025. The model keeps 1 January of the year 1 for a date nobody gave.
    nothing = {field: "UNKNOWN" for field in CHOICES}
    nothing |= dict.fromkeys(MEASURES, -1.0) | dict.fromkeys(DATES, "0001-01-01")
    earlier = FACTS | {"assessment_date": "2025-06-16"}
    children = [FACTS, nothing, earlier]
    dataset = _dataset(2026)
    person = {name: [1, 1, 1] for name in dataset.person} | {"person_id": [1, 2, 3]}
    for field in FACTS:
        values = [_text(child[field]) for child in children]
        person[PREFIX + field] = (
            np.array(values, "datetime64[s]") if field in DATES else values
        )
    dataset.person = pd.DataFrame(person)
    dataset.save(tmp_path / "saved.h5")
    simulation = Microsimulation(dataset=dataset)
    export = UKSingleYearDataset.from_simulation(simulation, fiscal_year=2026)
    for copied in (
        simulation,
        simulation.clone(),
        Simulation(dataset=simulation.to_input_dataframe()),
        Microsimulation(dataset=export),
        Microsimulation(dataset=UKSingleYearDataset(tmp_path / "saved.h5")),
    ):
        expected = [YES, "MISSING_FACTS", "UNSUPPORTED_DATE"]
        assert _status(copied, 2026) == expected


def _text(value):
    return str(value.date()) if isinstance(value, pd.Timestamp) else value


@pytest.mark.parametrize("route", ["set", "household", "frame", "dataset"])
@pytest.mark.parametrize(
    "field,value,other",
    [
        ("financial_basis", np.ma.array([0], mask=True), 0),
        ("financial_basis", np.ma.array([1], mask=True), 0),
        ("walking_distance", np.ma.array([2.0], mask=True), 2.5),
        ("walking_distance", np.ma.array([2.5], mask=True), 2.5),
        ("assessment_date", np.ma.array(["2026-06-15"], mask=True), "2026-06-15"),
        ("assessment_date", np.ma.array(["2025-06-15"], mask=True), "2026-06-15"),
        ("financial_basis", np.array(True), 0),
        ("financial_basis", np.array(False), 1),
        ("walking_distance", np.array(True), 2.5),
        ("walking_distance", np.array(np.datetime64("2026-06-15")), 2.5),
        ("walking_distance", np.complex128(2.5 + 1j), 2.5),
        ("financial_basis", np.longdouble("0.99999999999999999995"), 0),
        ("financial_basis", np.longdouble("1.0000000000000000001"), 0),
        ("financial_basis", np.timedelta64(0, "ns"), 0),
        (
            "assessment_date",
            pd.Timestamp("2026-06-15 00:00:00.000000001"),
            "2026-06-15",
        ),
        ("walking_distance", np.longdouble("2.5"), 2.5),
        ("walking_distance", np.timedelta64(2, "ns"), 2.5),
        ("walking_distance", np.inf, 2.5),
        ("financial_basis", np.array(0), 1),
        ("walking_distance", np.array(2.5), 2.5),
        ("assessment_date", np.array("2026-06-15"), "2026-06-15"),
    ],
)
def test_reject_before_conversion(route, field, value, other):
    name = PREFIX + field
    if route == "household" and type(value) is float and np.isinf(value):
        assert _status(_children(FACTS | {field: value}), 2026) == [INVALID]
        return
    # Preserve the original scalar. Pandas inference can itself lose precision.
    column = pd.Series([value], dtype=object)
    with pytest.raises((ValueError, SituationParsingError), match=name):
        if route == "set":
            if np.ma.isMaskedArray(value):
                _child().set_input(name, 2026, value)
            else:
                _children(FACTS, FACTS).set_input(name, 2026, [value, other])
        elif route == "household":
            _children(FACTS | {field: value}, dates_as_text=False)
        elif route == "frame":
            frame = _frame().copy()
            frame[name + "__2026"] = column
            Simulation(dataset=frame)
        else:
            dataset = _dataset(2026, **FACTS)
            dataset.person[name] = column
            Microsimulation(dataset=dataset)


def test_native_values_remain_usable():
    child = _child()
    for choice in (
        FACTS["financial_basis"],
        0,
        np.uint64(0),
        pd.Series(["TARGETED_FSM_512ZB4"]),
    ):
        child.set_input(PREFIX + "financial_basis", 2026, choice)
        child.set_input(PREFIX + "walking_distance", 2026, [np.float32(2.5)])
        child.set_input(PREFIX + "assessment_date", 2026, [pd.Timestamp("2026-06-15")])
        assert _status(child, 2026) == [YES]


@pytest.mark.parametrize("field", FACTS)
def test_a_calculated_value_can_be_set_again(field):
    """A simulation from a dataset gives a weighted subclass of pandas' Series,
    on its own and as a column of its exported frame."""
    simulation = Microsimulation(dataset=_dataset(2026, **FACTS))
    calculated = simulation.calculate(PREFIX + field, 2026)
    assert isinstance(calculated, pd.Series) and type(calculated) is not pd.Series
    simulation.set_input(PREFIX + field, 2026, calculated)
    assert _status(simulation, 2026) == [YES]
    child = _child()
    child.set_input(PREFIX + field, 2026, calculated)
    assert _status(child, 2026) == [YES]
    frame = _frame().copy()
    frame[f"{PREFIX}{field}__2026"] = calculated
    assert _status(Simulation(dataset=frame), 2026) == [YES]


class _CoreDataset(Dataset):
    """A policyengine-core dataset held in memory."""

    def __init__(self, dataset):
        self.arrays = {
            name: {dataset.time_period: column.to_numpy()}
            for table in dataset.tables
            for name, column in table.items()
        }

    def load_dataset(self):
        return self.arrays


@pytest.mark.parametrize("facts", [FACTS, {"walking_distance": 2.5}])
def test_an_export_or_a_core_dataset_can_be_loaded(tmp_path, facts):
    """All the facts, or one: main has none of these inputs."""
    dataset = _dataset(2026, **facts)
    simulation = Microsimulation(dataset=dataset)
    expected = _status(simulation, 2026)
    assert expected == [YES if facts == FACTS else "MISSING_FACTS"]
    export = UKSingleYearDataset.from_simulation(simulation, fiscal_year=2026)
    several = UKMultiYearDataset(datasets=[_dataset(2025), export])
    export.save(tmp_path / "export.h5")
    for copied in (
        Microsimulation(dataset=export),
        Simulation(dataset=export),
        Microsimulation(dataset=several),
        Microsimulation(dataset=UKSingleYearDataset(tmp_path / "export.h5")),
        Simulation(dataset=simulation.to_input_dataframe()),
        Microsimulation(dataset=_CoreDataset(dataset)),
    ):
        assert _status(copied, 2026) == expected


def test_an_index_with_one_plain_value_for_each_person_is_read():
    children = _children(FACTS, FACTS)
    for field, values in (
        ("assessment_date", pd.DatetimeIndex(["2026-06-15"] * 2)),
        ("verified_date_of_birth", pd.Index(["2014-01-15"] * 2)),
        ("walking_distance", pd.Index([2.5, 2.5])),
        ("nearer_suitable_school_count", pd.RangeIndex(1, 3)),
        ("financial_basis", pd.Index(["TARGETED_FSM_512ZB4"] * 2)),
        ("financial_basis", pd.Index([0, 0])),
    ):
        children.set_input(PREFIX + field, 2026, values)
        assert _status(children, 2026) == [YES] * 2


@pytest.mark.parametrize(
    "field, values",
    [
        ("assessment_date", pd.DatetimeIndex(["2026-06-15 09:00"])),
        ("assessment_date", pd.DatetimeIndex(["2026-06-15"], tz="UTC")),
        ("assessment_date", pd.PeriodIndex(["2026-06"], freq="M")),
        ("assessment_date", pd.Index([20_000])),
        ("walking_distance", pd.to_timedelta([2], unit="D")),
        ("walking_distance", pd.Index([True])),
        ("walking_distance", pd.MultiIndex.from_tuples([(2.5, 2.5)])),
        ("financial_basis", pd.Index([0.0])),
        ("financial_basis", pd.Index(["yes"])),
    ],
)
def test_an_index_of_other_values_is_refused(field, values):
    child = _child()
    with pytest.raises(ValueError):
        child.set_input(PREFIX + field, 2026, values)
    assert _status(child, 2026) == [YES]


def test_pandas_reads_a_month_in_a_frame_as_its_first_day(tmp_path):
    """The column holds 1 June 2026 before the model sees it. The page says so.
    Set directly, or as text in a frame, a month is refused."""
    month = np.datetime64("2026-06")
    for route in ("frame", "dataset"):
        simulation = _given(route, tmp_path, assessment_date=month)
        assert str(simulation.calculate(PREFIX + "assessment_date", 2026)[0])[:10] == (
            "2026-06-01"
        )
        with pytest.raises(ValueError):
            _given(route, tmp_path, assessment_date="2026-06")
    with pytest.raises(ValueError):
        _given("set", tmp_path, assessment_date=month)
