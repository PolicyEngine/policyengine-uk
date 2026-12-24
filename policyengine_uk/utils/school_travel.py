"""Vectorized constituent facts for statutory school-travel eligibility.

These helpers combine evidence about distinct statutory conditions. They do
not infer missing facts, calculate transport costs, or certify a final award.
"""

import numpy as np
from policyengine_core.model_api import Enum


class SchoolTravelFact(Enum):
    YES = "Yes, certified at the assessment date"
    NO = "No, certified at the assessment date"
    UNKNOWN = "Not reported"


class SchoolTravelTerritory(Enum):
    ENGLAND = "England"
    OTHER_TERRITORY = "Outside England"
    UNKNOWN = "Not reported"


class SchoolTravelContext(Enum):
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
class SchoolTravelMobility(Enum):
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


class SchoolTravelSafety(Enum):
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


class SchoolTravelFinancialBasis(Enum):
    TARGETED_FSM_512ZB4 = "Within Education Act 1996 section 512ZB(4)"
    NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC = (
        "Neither targeted free school meals nor a current maximum WTC award"
    )
    MAX_WTC_ONLY = "Current maximum WTC basis only, unsupported in this component"
    UNKNOWN = "Not reported"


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

# Education Act 1996 s. 8 with SI 1998/1607 and SI 1997/1970, in whole years of
# age. Compulsory school age starts at five, or on the next 31 August, 31
# December or 31 March, so every child has reached it at six. It ends on the
# last Friday in June, at 15 for someone who turns 16 that summer and at 16 for
# everyone else.
COMPULSORY_SCHOOL_AGE_CAN_START = 5
COMPULSORY_SCHOOL_AGE_HAS_STARTED = 6
COMPULSORY_SCHOOL_AGE_CAN_END = 15
COMPULSORY_SCHOOL_AGE_HAS_ENDED = 17


def is_listed(value):
    """Whether each Enum value is one of its members.

    Core stores an integer input as a member's position without checking it.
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


def compulsory_school_age_fact(value, age):
    """The compulsory school age certificate, invalid where age rules it out.

    From five to six, and at 15 and 16, the answer depends on the date, so the
    certificate stands.
    """
    fact = certified_fact(value, value.possible_values.YES)
    cannot_be = (age < COMPULSORY_SCHOOL_AGE_CAN_START) | (
        age >= COMPULSORY_SCHOOL_AGE_HAS_ENDED
    )
    must_be = (age >= COMPULSORY_SCHOOL_AGE_HAS_STARTED) & (
        age < COMPULSORY_SCHOOL_AGE_CAN_END
    )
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
