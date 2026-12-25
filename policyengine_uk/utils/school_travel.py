"""Vectorized constituent facts for statutory school-travel eligibility.

These helpers combine evidence about distinct statutory conditions. They do
not infer missing facts, calculate transport costs, or certify a final award.
"""

from datetime import date, datetime
import re

import numpy as np
import pandas as pd
from policyengine_core.enums import EnumArray
from policyengine_core.model_api import Enum, Variable


OFF_LIST = -1
# Exact scalar types. NumPy also treats time spans as integers.
INTEGERS = (int, *(np.dtype(code).type for code in "bBhHiIlLqQ"))
FLOATS = (float, np.float16, np.float32, np.float64)
TEXT = (str, np.str_)


class SchoolTravelInput(Enum):
    """Check choices before narrowing to Core's 16-bit positions."""

    @classmethod
    def encode(cls, array):
        if (
            type(array) not in (np.ndarray, EnumArray, ChoicePositions)
            or array.ndim != 1
        ):
            raise ValueError(f"Give one value of {cls.__name__} for each person.")
        if getattr(array, "possible_values", None) not in (None, cls):
            raise ValueError(f"Every member given must belong to {cls.__name__}.")
        if array.dtype.kind in "iu":
            given = np.asarray(array)
            listed = (given >= 0) & (given < len(cls))
            encoded = np.full(given.shape, OFF_LIST, dtype=np.int16)
            encoded[listed] = given[listed]
            return super().encode(encoded)
        if array.dtype.kind in "SU":
            return super().encode(array)
        if any(isinstance(item, Enum) for item in array):
            if all(type(item) is cls for item in array):
                return super().encode(array)
            raise ValueError(f"Every member given must belong to {cls.__name__}.")
        positions = (cls.position(item, household=False) for item in array)
        return super().encode(np.fromiter(positions, dtype=np.int16))

    @classmethod
    def position(cls, value, household=True):
        if type(value) in TEXT and value in cls.__members__:
            return cls[value].index
        if type(value) in INTEGERS or (
            household and type(value) in FLOATS and value.is_integer()
        ):
            return int(value) if 0 <= value < len(cls) else OFF_LIST
        raise ValueError(f"'{value}' is not a known value for {cls.__name__}.")


class ChoicePositions(EnumArray):
    """Positions that check each value written to them.

    Core writes the steps of an axis into an array of default positions, which
    would cut 0.5 down to 0.
    """

    def __setitem__(self, key, value):
        if np.ndim(value):
            value = [self.possible_values.position(item) for item in value]
        else:
            value = self.possible_values.position(np.asarray(value)[()])
        super().__setitem__(key, value)


class SchoolTravelChoice(Variable):
    """An input that takes one value from a list."""

    def check_set_value(self, value):
        try:
            return self.possible_values.position(value)
        except ValueError as error:
            raise ValueError(f"{self.name}: {error}") from None

    def default_array(self, array_size):
        return super().default_array(array_size).view(ChoicePositions)


class CalendarDays(np.ndarray):
    """Days that refuse a number written to them.

    Core writes the steps of an axis into an array of default days, where numpy
    would read 1.5 as 2 January 1970.
    """

    def __setitem__(self, key, value):
        if self.dtype.kind == "M" and np.asarray(value).dtype.kind != "M":
            raise ValueError(
                "An axis can't run over a date. Give the year, month and day."
            )
        super().__setitem__(key, value)


class SchoolTravelDate(Variable):
    """An input that takes a full calendar date."""

    def check_set_value(self, value):
        try:
            return calendar_day(value)
        except ValueError:
            raise ValueError(
                f"Can't deal with date: {value!r} for {self.name}. Give the year, "
                "month and day as YYYY-MM-DD."
            ) from None

    def default_array(self, array_size):
        return super().default_array(array_size).view(CalendarDays)


class SchoolTravelMeasure(Variable):
    """An input that takes a distance or a count."""

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Keep a distance just over a limit above it, and a fraction that shows
        # a count is not whole.
        self.dtype = np.float64

    def check_set_value(self, value):
        try:
            if type(value) in INTEGERS + FLOATS + TEXT:
                return float(value)
        except (ValueError, OverflowError):
            pass
        raise ValueError(f"Can't deal with {value!r} for {self.name}. Give one number.")


# A full date, alone or with a time of midnight.
FULL_DATE = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})([T ]00(:00(:00(\.0+)?)?)?)?")


def calendar_day(value):
    """A full calendar day or a missing date, without rounding a time."""
    missing = np.datetime64("NaT", "D")
    if value is None or value is pd.NA or value is pd.NaT:
        return missing
    if type(value) in FLOATS and np.isnan(value):
        return missing
    if type(value) is np.datetime64:
        if np.isnat(value):
            return missing
        text = "" if np.datetime_data(value.dtype)[0] in "YMW" else str(value)
    elif type(value) in (date, datetime, pd.Timestamp):
        # isoformat includes pandas' nanoseconds and any time zone.
        text = value.isoformat()
    elif type(value) in TEXT:
        if value in ("", "NaT"):
            return missing
        text = value
    else:
        raise ValueError("not a date")
    full = FULL_DATE.fullmatch(text)
    # Python's date refuses a day that doesn't exist, and the year 0.
    if full is None:
        raise ValueError("not a full date")
    return np.datetime64(date.fromisoformat(full[1]), "D")


class SchoolTravelFact(SchoolTravelInput):
    YES = "Yes, certified at the assessment date"
    NO = "No, certified at the assessment date"
    UNKNOWN = "Not reported"


class SchoolTravelTerritory(SchoolTravelInput):
    ENGLAND = "England"
    OTHER_TERRITORY = "Outside England"
    UNKNOWN = "Not reported"


class SchoolTravelContext(SchoolTravelInput):
    REGISTERED_SINGLE_NEW_ASSESSMENT = "Registered pupil, single school, new assessment"
    ALTERNATIVE_PROVISION = "Alternative provision"
    TEMPORARY_EXCLUSION = "Temporary exclusion"
    DUAL_REGISTRATION = "Dual registration"
    CONDITIONAL_EHCP = "Conditional Education, Health and Care plan placement"
    CONTINUED_PROTECTED = "Continued or protected provision"
    DISCRETIONARY = "Discretionary arrangements"
    OTHER = "Other assessment context"
    UNKNOWN = "Not reported"


# A child who can walk only if accompanied is eligible where it is not reasonable
# to expect the parent to accompany them or make other suitable arrangements:
# DfE statutory guidance, May 2026, paragraphs 50 to 52 and the Child P example.
# Stored inputs hold a member's position, so add a new member at the end.
class SchoolTravelMobility(SchoolTravelInput):
    UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY = (
        "Assessed unable to walk even accompanied because of special "
        "educational needs, disability or mobility problems"
    )
    ABLE_TO_WALK = (
        "Assessed able to walk alone, or if accompanied with no good reason found "
        "why the parent cannot accompany the child or make other suitable "
        "arrangements"
    )
    UNKNOWN = "Not reported"
    ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY = (
        "Assessed able to walk only if accompanied because of special "
        "educational needs, disability or mobility problems, where the parent "
        "cannot reasonably be expected to accompany the child or make other "
        "suitable arrangements"
    )


class SchoolTravelSafety(SchoolTravelInput):
    UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE = (
        "Unsafe even accompanied, with no reasonable safe alternative"
    )
    SAFE_ACCOMPANIED_ROUTE = (
        "Safe route for the child alone, or if accompanied with no good reason "
        "found why the parent cannot accompany the child or make other suitable "
        "arrangements"
    )
    UNKNOWN = "Not reported"
    SAFE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY = (
        "Safe only if accompanied, where the parent cannot reasonably be "
        "expected to accompany the child or make other suitable arrangements"
    )


class SchoolTravelFinancialBasis(SchoolTravelInput):
    TARGETED_FSM_512ZB4 = "Within Education Act 1996 section 512ZB(4)"
    NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC = (
        "Neither targeted free school meals nor a current maximum WTC award"
    )
    MAX_WTC_ONLY = "Current maximum WTC basis only, unsupported in this component"
    UNKNOWN = "Not reported"


SCHOOL_TRAVEL_INPUTS = frozenset(
    {
        "school_travel_assessment_date",
        "school_travel_verified_date_of_birth",
        "school_travel_assessment_territory",
        "school_travel_assessment_context",
        "school_travel_compulsory_school_age",
        "school_travel_qualifying_school",
        "school_travel_nearer_school_arrangements",
        "school_travel_suitable_boarding_arrangements",
        "school_travel_walking_distance",
        "school_travel_road_distance",
        "school_travel_nearer_suitable_school_count",
        "school_travel_mobility_assessment",
        "school_travel_route_safety",
        "school_travel_financial_basis",
        "school_travel_religion_or_belief_preference",
        "school_travel_nearer_suitable_belief_school",
    }
)


def check_school_travel_input(variable, values):
    """Check each original value before NumPy can coerce a mixed list."""
    # A simulation from a dataset gives a weighted subclass of Series.
    if isinstance(values, (pd.Series, pd.Index)):
        if variable.value_type == Enum and values.dtype.kind in "iu":
            values = values.values  # Only native integer columns hold positions.
        else:
            values = values.to_numpy()
    if variable.value_type == Enum:
        if type(values) in TEXT + INTEGERS:
            values = [values]
        if type(values) in (list, tuple):
            values = np.fromiter(values, dtype=object)
        try:
            return variable.possible_values.encode(values)
        except ValueError as error:
            raise ValueError(
                f"{variable.name} takes a name or a position. {error}"
            ) from None
    if type(values) in (np.ndarray, CalendarDays) and values.ndim:
        if values.dtype.kind == "S":
            values = np.char.decode(values)
    elif type(values) not in (list, tuple):
        values = [values]
    checked = np.array(
        [variable.check_set_value(value) for value in values], variable.dtype
    )
    # Household infinities already have a defined INVALID_FACTS result.
    if variable.dtype == np.float64 and not np.isfinite(checked).all():
        raise ValueError(f"{variable.name} requires finite measurements.")
    return checked


class SchoolTravelEligibilityStatus(Enum):
    ELIGIBLE_IN_SUPPORTED_COMPONENT = "Eligible in the supported component"
    NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT = "Not eligible in the supported component"
    INVALID_FACTS = "Invalid constituent facts"
    UNSUPPORTED_CONTEXT = "Unsupported assessment context"
    UNSUPPORTED_DATE = "Unsupported assessment date or storage year"
    MISSING_FACTS = "Missing constituent facts"


FALSE = 0
TRUE = 1
UNKNOWN = 2
INVALID = 3
UNSUPPORTED = 4

# Education Act 1996 s. 8, SI 1998/1607 and SI 1997/1970: when compulsory school
# age starts and ends.
COMPULSORY_SCHOOL_AGE_STARTS_AFTER = 5
COMPULSORY_SCHOOL_AGE_ENDS_AROUND = 16
MARCH, JUNE, JULY, AUGUST, SEPTEMBER, DECEMBER = 2, 5, 6, 7, 8, 11
ONE_DAY = np.timedelta64(1, "D")


def is_listed(value):
    """Whether each Enum value is one of its members.

    Core stores an integer input as a member's position without checking it, and
    SchoolTravelInput stores any other integer as OFF_LIST.
    """
    return np.any([value == member for member in value.possible_values], axis=0)


def certified_fact(value, *positives):
    """A certified Enum fact, true for any of the positive members given.

    An absent certificate remains unknown. A value that isn't a member is
    invalid.
    """
    is_positive = np.any([value == positive for positive in positives], axis=0)
    return np.select(
        [~is_listed(value), value == value.possible_values.UNKNOWN, is_positive],
        [INVALID, UNKNOWN, TRUE],
        default=FALSE,
    )


def _month_end(year, month):
    """The last day of a month, given the calendar year and a month from 0."""
    months = (year - 1970) * 12 + month
    return (months + 1).astype("datetime64[M]").astype("datetime64[D]") - ONE_DAY


def _last_friday_in_june(year):
    last_day = _month_end(year, JUNE)
    # Day 1 of numpy's calendar, 2 January 1970, was a Friday.
    return last_day - (last_day.astype(np.int64) - 1) % 7 * ONE_DAY


def compulsory_school_age_dates(birth):
    """The first day of compulsory school age, and the earliest and latest last day.

    It starts on the fifth birthday if that is 31 March, 31 August or 31
    December, and otherwise on the next of those days. It ends with the last
    Friday in June. That is the one before the sixteenth birthday if the
    birthday comes before the next school year begins, and otherwise the first
    one on or after the birthday. A school year begins with the school's first
    term after July (s. 579), so for a birthday in August or September the
    school's term dates decide, and the two last days differ.
    """
    year = birth.astype("datetime64[Y]").astype(np.int64) + 1970
    month = birth.astype("datetime64[M]").astype(np.int64) % 12
    start_month = np.select(
        [month <= MARCH, month <= AUGUST], [MARCH, AUGUST], DECEMBER
    )
    start = _month_end(year + COMPULSORY_SCHOOL_AGE_STARTS_AFTER, start_month)

    sixteen = year + COMPULSORY_SCHOOL_AGE_ENDS_AROUND
    this_june = _last_friday_in_june(sixteen)
    next_june = _last_friday_in_june(sixteen + 1)
    earliest = np.where(month <= SEPTEMBER, this_june, next_june)
    latest = np.where(month <= JULY, this_june, next_june)
    return start, earliest, latest


def compulsory_school_age_fact(value, assessment, birth):
    """The compulsory school age certificate, invalid where the dates rule it out."""
    fact = certified_fact(value, value.possible_values.YES)
    start, earliest_end, latest_end = compulsory_school_age_dates(birth)
    cannot_be = (assessment < start) | (assessment > latest_end)
    must_be = (assessment >= start) & (assessment <= earliest_end)
    contradicted = ((fact == TRUE) & cannot_be) | ((fact == FALSE) & must_be)
    return np.where(contradicted, INVALID, fact)


def measured_fact(value, condition, integral=False):
    """Validate a nonnegative measured fact before using its predicate."""
    invalid = ~np.isfinite(value) | (value < -1) | ((value < 0) & (value != -1))
    invalid = invalid | (integral & (np.floor(value) != value) & (value != -1))
    return np.where(
        value == -1,
        UNKNOWN,
        np.where(invalid, INVALID, np.where(condition, TRUE, FALSE)),
    )


def all_facts(*facts):
    """A known false condition rules out a route despite irrelevant gaps."""
    values = np.stack(facts)
    return np.select(
        [
            np.any(values == FALSE, axis=0),
            np.any(values == INVALID, axis=0),
            np.any(values == UNSUPPORTED, axis=0),
            np.any(values == UNKNOWN, axis=0),
        ],
        [FALSE, INVALID, UNSUPPORTED, UNKNOWN],
        default=TRUE,
    )


def any_route(*routes):
    """A proven route establishes eligibility despite irrelevant gaps."""
    values = np.stack(routes)
    return np.select(
        [
            np.any(values == TRUE, axis=0),
            np.all(values == FALSE, axis=0),
            np.any(values == INVALID, axis=0),
            np.any(values == UNSUPPORTED, axis=0),
        ],
        [TRUE, FALSE, INVALID, UNSUPPORTED],
        default=UNKNOWN,
    )


def attained_age(assessment, birth):
    """Age attained on an explicit calendar date, without fiscal conversion."""
    assessment_year = assessment.astype("datetime64[Y]").astype(np.int64)
    birth_year = birth.astype("datetime64[Y]").astype(np.int64)
    assessment_month = assessment.astype("datetime64[M]").astype(np.int64) % 12
    birth_month = birth.astype("datetime64[M]").astype(np.int64) % 12
    assessment_day = (
        (assessment - assessment.astype("datetime64[M]"))
        .astype("timedelta64[D]")
        .astype(np.int64)
    )
    birth_day = (
        (birth - birth.astype("datetime64[M]"))
        .astype("timedelta64[D]")
        .astype(np.int64)
    )
    before_birthday = (assessment_month < birth_month) | (
        (assessment_month == birth_month) & (assessment_day < birth_day)
    )
    return assessment_year - birth_year - before_birthday
