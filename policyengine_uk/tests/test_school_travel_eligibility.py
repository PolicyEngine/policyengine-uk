"""Public contracts for date-specific, noncash school-travel eligibility.

Education Act 1996 Schedule 35B and sections 8, 444(5), 512ZB and 579;
DfE May 2026 guidance pages 6, 11, 16–18 and 48. Expected legal values
come from those sources. Software support is explicitly limited to 2026.
"""

import ast
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from policyengine_core.errors import SituationParsingError

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.model_api import STOCK, YEAR
from policyengine_uk.programs import budget_programs

PACKAGE = Path(__file__).parents[1]
PREFIX = "school_travel_"
ASSESSMENT = PREFIX + "assessment_date"
BIRTH = PREFIX + "verified_date_of_birth"
CSA = PREFIX + "compulsory_school_age"
COUNT = PREFIX + "nearer_suitable_school_count"
WALK = PREFIX + "walking_distance"
FINANCIAL = PREFIX + "financial_basis"
STATUS = PREFIX + "eligibility_status"
AVAILABLE = PREFIX + "eligibility_available"
ELIGIBLE = PREFIX + "statutory_eligible"
YES = "ELIGIBLE_IN_SUPPORTED_COMPONENT"
NO = "NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT"
INVALID = "INVALID_FACTS"

# Source: Schedule 35B insertion annotation: paragraphs 2–10,14,15 applied
# from 1 September 2007; the remaining routes applied from 1 September 2008.
# These dates describe this Schedule's application, not creation of section 444.
SOURCE_PARAMETERS = {
    "walking_distance_age_boundary": (8, "year", "2007-09-01"),
    "walking_distance_under_age_boundary": (2, "mile", "2007-09-01"),
    "walking_distance_at_or_above_age_boundary": (3, "mile", "2007-09-01"),
    "extended_rights_secondary_age": (11, "year", "2007-09-01"),
    "extended_rights_minimum_walking_distance": (2, "mile", "2007-09-01"),
    "secondary_maximum_road_distance": (6, "mile", "2008-09-01"),
    "religion_or_belief_maximum_road_distance": (15, "mile", "2008-09-01"),
    "secondary_nearer_school_count_limit": (3, "school", "2008-09-01"),
}

INPUT_DEFAULTS = {
    ASSESSMENT: "0001-01-01",
    BIRTH: "0001-01-01",
    PREFIX + "assessment_territory": "UNKNOWN",
    PREFIX + "assessment_context": "UNKNOWN",
    CSA: "UNKNOWN",
    PREFIX + "qualifying_school": "UNKNOWN",
    PREFIX + "nearer_school_arrangements": "UNKNOWN",
    PREFIX + "suitable_boarding_arrangements": "UNKNOWN",
    WALK: -1,
    PREFIX + "road_distance": -1,
    COUNT: -1,
    PREFIX + "mobility_assessment": "UNKNOWN",
    PREFIX + "route_safety": "UNKNOWN",
    FINANCIAL: "UNKNOWN",
    PREFIX + "religion_or_belief_preference": "UNKNOWN",
    PREFIX + "nearer_suitable_belief_school": "UNKNOWN",
}


def _facts():
    return {
        ASSESSMENT: "2026-06-15",
        BIRTH: "2014-01-15",
        PREFIX + "assessment_territory": "ENGLAND",
        PREFIX + "assessment_context": "REGISTERED_SINGLE_NEW_ASSESSMENT",
        CSA: "YES",
        PREFIX + "qualifying_school": "YES",
        PREFIX + "nearer_school_arrangements": "YES",
        PREFIX + "suitable_boarding_arrangements": "NO",
        WALK: 2.5,
        PREFIX + "road_distance": 5,
        COUNT: 2,
        PREFIX + "mobility_assessment": "ABLE_TO_WALK",
        PREFIX + "route_safety": "SAFE_ACCOMPANIED_ROUTE",
        FINANCIAL: "TARGETED_FSM_512ZB4",
        PREFIX + "religion_or_belief_preference": "NO",
        PREFIX + "nearer_suitable_belief_school": "NO",
    }


def _situation(facts=None, legacy_age=12):
    child = {"age": {2026: legacy_age}}
    child.update({k: {2026: v} for k, v in (facts or _facts()).items()})
    return {
        "people": {"person1": child},
        "benunits": {"benunit": {"members": ["person1"]}},
        "households": {"household": {"members": ["person1"]}},
    }


def _assert_status(simulation, expected, period=2026):
    np.testing.assert_array_equal(simulation.calculate(STATUS, period), [expected])
    np.testing.assert_array_equal(
        simulation.calculate(AVAILABLE, period), [expected in (YES, NO)]
    )
    np.testing.assert_array_equal(
        simulation.calculate(ELIGIBLE, period), [expected == YES]
    )


def _registered_system():
    system = CountryTaxBenefitSystem()
    # Fail RED for the actual missing new variable before testing its contracts.
    assert STATUS in system.variables, f"Missing new variable: {STATUS}"
    return system


def test_source_parameters_retain_native_values_units_and_schedule_dates():
    system = _registered_system()
    directory = PACKAGE / "parameters/gov/dfe/school_travel"
    processed = system.parameters("2026-01-01").gov.dfe.school_travel
    for name, (expected, unit, first_date) in SOURCE_PARAMETERS.items():
        raw = yaml.safe_load((directory / f"{name}.yaml").read_text())
        values = {str(key): value for key, value in raw["values"].items()}
        assert min(values) == first_date
        assert values[first_date] == expected
        assert raw["metadata"]["unit"] == unit
        assert getattr(processed, name) == expected


def test_public_month_requests_preserve_native_stock_values_and_types():
    simulation = Simulation(situation=_situation())
    _assert_status(simulation, YES)
    for name in [*INPUT_DEFAULTS, STATUS, AVAILABLE, ELIGIBLE]:
        variable = simulation.tax_benefit_system.variables[name]
        assert variable.entity.key == "person"
        assert variable.definition_period == YEAR
        assert variable.quantity_type == STOCK
    for method in (simulation.calculate, simulation.calculate_output):
        for name, expected in (
            (STATUS, YES),
            (AVAILABLE, True),
            (ELIGIBLE, True),
            (COUNT, 2),
            (WALK, 2.5),
            (FINANCIAL, "TARGETED_FSM_512ZB4"),
        ):
            np.testing.assert_array_equal(method(name, "2026-07"), [expected])
        for name, expected in ((ASSESSMENT, "2026-06-15"), (BIRTH, "2014-01-15")):
            np.testing.assert_array_equal(
                method(name, "2026-07"), np.array([expected], dtype="datetime64[D]")
            )
        assert method(ASSESSMENT, "2026-07").dtype == np.dtype("datetime64[D]")


def test_public_setters_recompute_birthdays_counts_and_certified_facts():
    facts = _facts()
    facts.update(
        {
            BIRTH: "2018-06-16",
            WALK: 2.5,
            PREFIX + "nearer_school_arrangements": "NO",
            FINANCIAL: "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC",
        }
    )
    simulation = Simulation(situation=_situation(facts, legacy_age=8))
    _assert_status(simulation, YES)  # Seven on 15 June; annual age at October is eight.
    simulation.set_input(BIRTH, 2026, np.array(["2018-06-15"], dtype="datetime64[D]"))
    _assert_status(simulation, NO)  # Correcting the certified birthday reaches eight.
    simulation.set_input(BIRTH, 2026, np.array(["2018-06-16"], dtype="datetime64[D]"))
    _assert_status(simulation, YES)
    simulation.set_input(
        ASSESSMENT, 2026, np.array(["2026-06-16"], dtype="datetime64[D]")
    )
    _assert_status(simulation, NO)  # Eight: within three miles, no other route.
    financial = simulation.tax_benefit_system.variables[FINANCIAL].possible_values
    simulation.set_input(FINANCIAL, 2026, np.array([financial.TARGETED_FSM_512ZB4]))
    _assert_status(simulation, YES)  # Primary extended route starts at eight.
    csa = simulation.tax_benefit_system.variables[CSA].possible_values
    simulation.set_input(CSA, 2026, np.array([csa.NO]))
    _assert_status(simulation, "INVALID_FACTS")  # Every eight-year-old is of age.
    simulation.set_input(CSA, 2026, np.array([csa.YES]))
    _assert_status(simulation, YES)

    simulation = Simulation(situation=_situation())  # A separate twelve-year-old.
    _assert_status(simulation, YES)
    simulation.set_input(COUNT, 2026, np.array([3.0]))
    _assert_status(simulation, NO)  # Twelve, third-nearest route is unavailable.
    simulation.set_input(COUNT, 2026, np.array([2.0]))
    _assert_status(simulation, YES)


def test_unsupplied_year_resets_dates_numeric_facts_and_enum_certificates():
    simulation = Simulation(situation=_situation())
    _assert_status(simulation, YES)
    for name, expected in INPUT_DEFAULTS.items():
        actual = simulation.calculate(name, 2027)
        if name in (ASSESSMENT, BIRTH):
            np.testing.assert_array_equal(
                actual, np.array([expected], dtype="datetime64[D]")
            )
        else:
            np.testing.assert_array_equal(actual, [expected])
    _assert_status(simulation, "UNSUPPORTED_DATE", 2027)
    _assert_status(simulation, YES, 2026)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
@pytest.mark.parametrize("bad_date", ["2026-02-30", "not-a-date", "2026-2-3"])
def test_malformed_dates_are_builder_errors_not_negative_eligibility(field, bad_date):
    system = _registered_system()
    assert field in system.variables, f"Missing new date input: {field}"
    facts = _facts()
    facts[field] = bad_date
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=_situation(facts))
    assert field in str(error.value)


@pytest.mark.parametrize("field", [WALK, PREFIX + "road_distance", COUNT])
@pytest.mark.parametrize("value", [float("nan"), -float("inf")])
def test_nonfinite_relevant_facts_are_invalid_or_rejected_at_input(field, value):
    system = _registered_system()
    facts = _facts()
    facts[field] = value
    try:
        simulation = Simulation(situation=_situation(facts))
    except (SituationParsingError, ValueError) as error:
        assert (
            field in str(error)
            or "nan" in str(error).lower()
            or "inf" in str(error).lower()
        )
        return
    _assert_status(simulation, "INVALID_FACTS")


def _within_walking_distance(**changes):
    """Twelve, 1.5 miles from school, no nearer place and no low income."""
    facts = _facts()
    facts.update(
        {
            WALK: 1.5,
            PREFIX + "road_distance": 1.5,
            PREFIX + "nearer_school_arrangements": "NO",
            FINANCIAL: "NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC",
        }
    )
    facts.update({PREFIX + name: value for name, value in changes.items()})
    return facts


@pytest.mark.parametrize("field", ["mobility_assessment", "route_safety"])
@pytest.mark.parametrize(
    "position, expected", [(0, YES), (1, NO), (2, "MISSING_FACTS"), (3, YES)]
)
def test_stored_positions_keep_their_meaning(field, position, expected):
    # Positions 0 to 2 are unable or unsafe, able or safe, and not reported. An
    # input saved before the accompaniment value was added holds one of them.
    simulation = Simulation(situation=_situation(_within_walking_distance()))
    simulation.set_input(PREFIX + field, 2026, np.array([position]))
    _assert_status(simulation, expected)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
def test_a_numpy_missing_date_is_a_missing_fact(field):
    simulation = Simulation(situation=_situation())
    _assert_status(simulation, YES)
    simulation.set_input(field, 2026, np.array(["NaT"], dtype="datetime64[D]"))
    _assert_status(simulation, "MISSING_FACTS")


# For each input, facts under which it alone decides the answer.
DECISIVE = {
    "assessment_territory": _facts(),
    "assessment_context": _facts(),
    "compulsory_school_age": _facts(),
    "qualifying_school": _facts(),
    "financial_basis": _facts(),
    "mobility_assessment": _within_walking_distance(),
    "route_safety": _within_walking_distance(),
    "nearer_school_arrangements": _within_walking_distance(walking_distance=4),
    "suitable_boarding_arrangements": _within_walking_distance(walking_distance=4),
    "religion_or_belief_preference": _facts()
    | {COUNT: 3, PREFIX + "road_distance": 10},
    "nearer_suitable_belief_school": _facts()
    | {
        COUNT: 3,
        PREFIX + "road_distance": 10,
        PREFIX + "religion_or_belief_preference": "YES",
    },
}


@pytest.mark.parametrize("field", list(DECISIVE))
@pytest.mark.parametrize("position", [99, -1])
def test_a_number_off_the_list_is_invalid(field, position):
    simulation = Simulation(situation=_situation(DECISIVE[field]))
    simulation.set_input(PREFIX + field, 2026, np.array([position]))
    _assert_status(simulation, "INVALID_FACTS")


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def _refused(field, value):
    """The error that a household with this value stops with."""
    with pytest.raises(SituationParsingError) as error:
        Simulation(situation=_situation(_facts() | {field: value}))
    return str(error.value)


@pytest.mark.parametrize("field", list(DECISIVE))
def test_a_choice_that_is_neither_a_name_nor_a_whole_number_is_refused(system, field):
    # Cut down to a whole number, 0.5 would be the first value on the list.
    for value in (0.5, True):
        assert PREFIX + field in _refused(PREFIX + field, value)
    for value in (
        *(-0.5, 1.9, 2.9, False, np.True_, float("nan"), float("inf")),
        *([0], [0.5], ["YES"], "0", "yes", " YES", "YES ", "", date(2026, 6, 15)),
    ):
        with pytest.raises(ValueError, match="is not a known value"):
            system.variables[PREFIX + field].check_set_value(value)


@pytest.mark.parametrize("field", list(DECISIVE))
def test_a_whole_number_off_the_list_is_invalid_in_a_household(system, field):
    facts = DECISIVE[field] | {PREFIX + field: 65_536}
    _assert_status(Simulation(situation=_situation(facts)), INVALID)
    for value in (-1, 99, -65_536, 10**30, 1e30):
        assert system.variables[PREFIX + field].check_set_value(value) == -1


@pytest.mark.parametrize(
    "value, expected",
    [
        ("TARGETED_FSM_512ZB4", YES),
        (0, YES),
        (0.0, YES),
        (np.int64(0), YES),
        (1, NO),
        (None, "MISSING_FACTS"),
    ],
)
def test_a_choice_can_be_a_name_or_a_position(value, expected):
    simulation = Simulation(situation=_situation(_facts() | {FINANCIAL: value}))
    _assert_status(simulation, expected)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
def test_a_date_without_a_full_day_is_refused(system, field):
    # numpy takes 2026-06 as 1 June and 2026 as a day in 1975.
    for value in ("2026-06", 2026):
        assert field in _refused(field, value)
    for value in (
        *("2026", "2026-W10", "20260615", "15/06/2026", "today", "now"),
        *("2026-02-29", "0000-06-15", "2026-06-15T10:00", "2026-06-15T00:00Z"),
        *(" 2026-06-15", 20260615, 2026.5, True, float("inf"), ["2026-06-15"]),
        np.datetime64("2026-06"),
        np.datetime64("2026"),
        np.datetime64("2026-06-15", "W"),
        datetime(2026, 6, 15, 10),
        pd.Timestamp("2026-06-15", tz="Asia/Tokyo"),
        pd.Period("2026-06", "M"),
    ):
        with pytest.raises(ValueError, match="Give the year, month and day"):
            system.variables[field].check_set_value(value)


@pytest.mark.parametrize(
    "field, day", [(ASSESSMENT, "2026-06-15"), (BIRTH, "2014-01-15")]
)
def test_a_full_date_can_be_text_or_a_date(system, field, day):
    facts = _facts() | {field: date.fromisoformat(day)}
    _assert_status(Simulation(situation=_situation(facts)), YES)
    for value in (
        day,
        f"{day} 00:00:00",
        datetime.fromisoformat(day),
        np.datetime64(day),
        np.datetime64(day, "h"),
        pd.Timestamp(day),
    ):
        assert system.variables[field].check_set_value(value) == np.datetime64(day)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
def test_a_missing_date_is_a_missing_fact_in_a_household(system, field):
    for value in (None, "0001-01-01", "NaT"):
        simulation = Simulation(situation=_situation(_facts() | {field: value}))
        _assert_status(simulation, "MISSING_FACTS")
    for value in (
        *("", float("nan"), np.float32("nan"), pd.NaT, pd.NA),
        np.datetime64("NaT", "D"),
    ):
        assert np.isnat(system.variables[field].check_set_value(value))


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({BIRTH: "1899-12-31"}, INVALID),  # 126, with a YES for school age
        ({BIRTH: "1899-12-31", CSA: "NO"}, NO),
        ({BIRTH: "0001-01-02"}, INVALID),
        ({BIRTH: "2026-06-16"}, INVALID),  # Born the day after
        ({ASSESSMENT: "1899-12-31"}, "UNSUPPORTED_DATE"),
        ({ASSESSMENT: "2028-02-29"}, "UNSUPPORTED_DATE"),
        ({BIRTH: "2012-02-29"}, YES),
    ],
)
def test_an_old_date_or_a_leap_day_is_read_as_written(changes, expected):
    _assert_status(Simulation(situation=_situation(_facts() | changes)), expected)


@pytest.mark.parametrize("field", [WALK, PREFIX + "road_distance", COUNT])
def test_a_measurement_that_is_not_a_number_is_refused(system, field):
    assert field in _refused(field, True)
    for value in (
        *(False, np.True_, [2], [2, 3], "two", "True", "2026-6-15", ""),
        *(date(2026, 6, 15), np.datetime64("2026-06-15"), np.timedelta64(2, "D")),
    ):
        with pytest.raises(ValueError, match="Give one number"):
            system.variables[field].check_set_value(value)


@pytest.mark.parametrize("field", [WALK, PREFIX + "road_distance", COUNT])
def test_a_measurement_can_be_text_or_missing(field):
    for value, expected in (
        (str(_facts()[field]), YES),
        (None, "MISSING_FACTS"),
        ("inf", INVALID),
    ):
        simulation = Simulation(situation=_situation(_facts() | {field: value}))
        _assert_status(simulation, expected)


def _along_an_axis(*axes):
    situation = _situation()
    situation["axes"] = [[{"period": 2026, "min": 0} | axis] for axis in axes]
    return Simulation(situation=situation)


def test_the_steps_of_an_axis_must_be_whole_positions():
    basis = {"name": FINANCIAL, "max": 3}
    walk = {"name": WALK, "max": 2.5, "count": 2}
    statuses = [YES, NO, "UNSUPPORTED_CONTEXT", "MISSING_FACTS"]
    simulation = _along_an_axis(basis | {"count": 4})
    assert list(simulation.calculate(STATUS, 2026)) == statuses
    simulation = _along_an_axis(basis | {"count": 4}, walk)
    assert sorted(simulation.calculate(STATUS, 2026)) == sorted([NO] * 4 + statuses)
    # Seven steps from 0 to 3 are half a position apart.
    for axes in ([basis | {"count": 7}], [basis | {"count": 7}, walk]):
        with pytest.raises(ValueError, match="'0.5' is not a known value"):
            _along_an_axis(*axes)


@pytest.mark.parametrize("field", [ASSESSMENT, BIRTH])
def test_an_axis_cannot_run_over_a_date(field):
    # numpy takes a number as a day counted from 1 January 1970: 20,619 is 15
    # June 2026, and 20,619.5 would be too.
    dates = {"name": field, "min": 20_619, "max": 20_620}
    walk = {"name": WALK, "max": 2.5, "count": 2}
    for axes in ([dates | {"count": 3}], [dates | {"count": 1}, walk]):
        with pytest.raises(ValueError, match="An axis can't run over a date"):
            _along_an_axis(*axes)
    # A child with dates can stand on an axis over another input.
    simulation = _along_an_axis(walk)
    assert list(simulation.calculate(STATUS, 2026)) == [NO, YES]
    assert (
        list(simulation.calculate(field, 2026)) == [np.datetime64(_facts()[field])] * 2
    )


@pytest.mark.parametrize(
    "assessment, birth, certificate, expected",
    [
        ("2026-06-15", "1990-01-01", "YES", "INVALID_FACTS"),  # 36
        ("2026-06-15", "2009-06-15", "YES", "INVALID_FACTS"),  # 17 that day
        # 16 since 1 December 2025, so of age until 26 June 2026.
        ("2026-06-15", "2009-12-01", "YES", YES),
        ("2026-06-15", "2021-06-16", "YES", "INVALID_FACTS"),  # Five the next day
        ("2026-06-15", "2014-01-15", "NO", "INVALID_FACTS"),  # 12
        ("2026-06-15", "2020-06-15", "NO", "INVALID_FACTS"),  # Six that day
        # Five on 1 June 2026, so not of age until 31 August.
        ("2026-06-15", "2021-06-01", "NO", NO),
        # 15, and 16 on 15 July 2026, so of age until 26 June.
        ("2026-06-26", "2010-07-15", "YES", YES),
        ("2026-06-27", "2010-07-15", "NO", NO),
    ],
)
def test_the_school_age_certificate_must_fit_the_birth_date(
    assessment, birth, certificate, expected
):
    # Education Act 1996 s. 8, SI 1998/1607 and SI 1997/1970.
    # Four miles is over the ordinary limit at any age, so the certificate decides.
    facts = _within_walking_distance(walking_distance=4)
    facts |= {ASSESSMENT: assessment, BIRTH: birth, CSA: certificate}
    _assert_status(Simulation(situation=_situation(facts)), expected)


# Assessment date, birth date, and the status with a YES and with a NO. The last
# Friday in June was 27 June in 2025 and is 26 June in 2026.
SCHOOL_AGE_DATES = [
    # Compulsory school age starts on or after the fifth birthday.
    ("2026-03-30", "2021-01-01", INVALID, NO),  # Five, and starts the next day
    ("2026-03-31", "2021-01-01", YES, INVALID),
    ("2026-03-30", "2021-03-31", INVALID, NO),  # Five the next day, and starts then
    ("2026-03-31", "2021-03-31", YES, INVALID),
    ("2026-06-15", "2021-06-15", INVALID, NO),  # Five that day, starts 31 August
    ("2026-08-30", "2021-04-01", INVALID, NO),
    ("2026-08-31", "2021-04-01", YES, INVALID),
    ("2026-12-30", "2021-09-01", INVALID, NO),
    ("2026-12-31", "2021-09-01", YES, INVALID),
    # It ends with the last Friday in June.
    ("2026-06-15", "2011-06-15", YES, INVALID),  # 15 that day
    ("2026-06-15", "2010-06-15", YES, INVALID),  # 16 that day, so ends 26 June
    ("2026-06-26", "2010-06-26", YES, INVALID),  # 16 on the leaving date
    ("2026-06-27", "2010-06-26", INVALID, NO),
    ("2026-06-26", "2010-07-31", YES, INVALID),  # 16 before the school year begins
    ("2026-06-27", "2010-07-31", INVALID, NO),
    ("2026-01-05", "2009-07-31", INVALID, NO),  # Ended 27 June 2025
    ("2026-06-26", "2009-10-01", YES, INVALID),  # 16 after the school year began
    ("2026-06-27", "2009-10-01", INVALID, NO),
    # 16 in August or September: a school year begins with the first term after
    # July (s. 579), so the school's term dates decide between two Junes.
    ("2026-06-26", "2010-08-31", YES, INVALID),
    ("2026-06-27", "2010-08-31", YES, NO),
    ("2026-06-26", "2009-08-31", YES, NO),
    ("2026-06-27", "2009-08-31", INVALID, NO),
    ("2026-06-26", "2009-09-01", YES, NO),
    ("2026-06-27", "2009-09-01", INVALID, NO),
]


@pytest.mark.parametrize("certificate, column", [("YES", 2), ("NO", 3)])
def test_the_school_age_certificate_is_checked_to_the_day(certificate, column):
    # Each child lives four miles from school, over the ordinary limit at any age.
    people = {
        f"child_{i}": {
            name: {2026: value}
            for name, value in (
                _within_walking_distance(walking_distance=4)
                | {ASSESSMENT: row[0], BIRTH: row[1], CSA: certificate}
            ).items()
        }
        for i, row in enumerate(SCHOOL_AGE_DATES)
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"benunit": {"members": list(people)}},
            "households": {"household": {"members": list(people)}},
        }
    )
    actual = dict(zip(SCHOOL_AGE_DATES, simulation.calculate(STATUS, 2026)))
    assert actual == {row: row[column] for row in SCHOOL_AGE_DATES}


POSITIVE_MOBILITY = "ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY"
POSITIVE_SAFETY = "UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE"


@pytest.mark.parametrize(
    "facts, unknown, invalid",
    [
        # Within three miles the mobility route applies, and beyond it the
        # ordinary one, so every distance gives the same answer.
        (_within_walking_distance(mobility_assessment=POSITIVE_MOBILITY), YES, YES),
        (_within_walking_distance(route_safety=POSITIVE_SAFETY), YES, YES),
        # With boarding arranged, only a child within three miles is eligible.
        (
            _within_walking_distance(
                route_safety=POSITIVE_SAFETY, suitable_boarding_arrangements="YES"
            ),
            "MISSING_FACTS",
            INVALID,
        ),
        # With low income as well, over two miles is enough at 12 by the
        # three-nearest-schools route, so boarding doesn't matter.
        (
            _within_walking_distance(
                route_safety=POSITIVE_SAFETY,
                suitable_boarding_arrangements="YES",
                financial_basis="TARGETED_FSM_512ZB4",
            ),
            YES,
            YES,
        ),
        # Without a mobility or route problem the distance decides.
        (_within_walking_distance(), "MISSING_FACTS", INVALID),
        # No route applies at any distance.
        (_within_walking_distance(qualifying_school="NO"), NO, NO),
    ],
    ids=["mobility", "route", "boarding", "low income", "neither", "no school"],
)
def test_a_distance_that_cannot_change_the_answer_is_not_needed(
    facts, unknown, invalid
):
    simulation = Simulation(situation=_situation(facts))
    for distance in (-1, -2, 0, 3, 3.00001, 4):
        simulation.set_input(WALK, 2026, np.array([distance], dtype=float))
        if distance in (-1, -2):
            _assert_status(simulation, unknown if distance == -1 else invalid)
        elif unknown in (YES, NO):
            _assert_status(simulation, unknown)


@pytest.mark.parametrize(
    "facts, expected",
    [
        (_facts() | {WALK: 2.0000001}, YES),
        (_within_walking_distance(walking_distance=3.0000001), YES),
        (_facts() | {PREFIX + "road_distance": 6.0000001}, NO),
        (_facts() | {COUNT: 2.00000001}, "INVALID_FACTS"),
    ],
    ids=["over two miles", "over three miles", "over six miles", "not a whole count"],
)
def test_a_measurement_just_over_a_limit_stays_over_it(facts, expected):
    _assert_status(Simulation(situation=_situation(facts)), expected)


def test_component_has_no_cash_proxy_dependencies():
    _registered_system()
    directory = PACKAGE / "variables/gov/dfe/school_travel"
    paths = list(directory.glob("*.py")) + [PACKAGE / "utils/school_travel.py"]
    assert paths and all(path.exists() for path in paths)
    called_strings = set()
    for path in paths:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                called_strings.update(
                    value.value
                    for value in node.args
                    if isinstance(value, ast.Constant) and isinstance(value.value, str)
                )
    assert {"free_school_meals", "working_tax_credit", "travel_grant"}.isdisjoint(
        called_strings
    )


def test_nonmonetary_eligibility_leaves_existing_receipts_and_budgets_unchanged():
    _registered_system()
    child = {"age": {2026: 12}}
    parent = {"age": {2026: 40}, "employment_income": {2026: 40_000}}
    base = {
        "people": {"person1": parent, "person2": child},
        "benunits": {"benunit": {"members": ["person1", "person2"]}},
        "households": {"household": {"members": ["person1", "person2"]}},
    }
    supported = {
        **base,
        "people": {
            "person1": dict(parent),
            "person2": {
                **child,
                **{name: {2026: value} for name, value in _facts().items()},
            },
        },
    }
    baseline_simulation = Simulation(situation=base)
    supported_simulation = Simulation(situation=supported)
    np.testing.assert_array_equal(
        supported_simulation.calculate(ELIGIBLE, 2026), [False, True]
    )
    for name in (
        "free_school_meals",
        "working_tax_credit",
        "travel_grant",
        "household_benefits",
        "household_net_income",
        "hbai_household_net_income",
        "gov_spending",
        "gov_balance",
    ):
        np.testing.assert_array_equal(
            supported_simulation.calculate(name, 2026),
            baseline_simulation.calculate(name, 2026),
            err_msg=f"Noncash eligibility changed {name}",
        )


def test_partial_registry_is_nonmonetary_and_excluded_from_budget_terms():
    _registered_system()
    registry = yaml.safe_load((PACKAGE / "programs.yaml").read_text())
    rows = [
        row for row in registry["programs"] if row["id"] == "school_travel_eligibility"
    ]
    assert len(rows) == 1
    row = rows[0]
    for key, expected in {
        "category": "Other",
        "agency": "DfE",
        "status": "partial",
        "coverage": "England",
        "variable": STATUS,
        "parameter_prefix": "gov.dfe.school_travel",
        "verified_start_year": 2026,
        "verified_end_year": 2026,
    }.items():
        assert row[key] == expected
    assert not {
        "budget",
        "group",
        "budget_uprating",
        "budget_dropped_when",
    }.intersection(row)
    assert {STATUS, AVAILABLE, ELIGIBLE}.isdisjoint(
        term.variable for term in budget_programs()
    )
