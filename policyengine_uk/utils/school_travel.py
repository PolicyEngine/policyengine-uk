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


class SchoolTravelMobility(Enum):
    UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY = (
        "Assessed unable to walk even accompanied because of special "
        "educational needs, disability or mobility problems"
    )
    ABLE_TO_WALK = "Assessed able to walk accompanied as necessary"
    UNKNOWN = "Not reported"


class SchoolTravelSafety(Enum):
    UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE = (
        "Unsafe even accompanied, with no reasonable safe alternative"
    )
    SAFE_ACCOMPANIED_ROUTE = "Safe route when accompanied as necessary"
    UNKNOWN = "Not reported"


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


def certified_fact(value, positive):
    """A certified Enum fact; an absent certificate remains unknown."""
    return np.where(
        value == value.possible_values.UNKNOWN,
        UNKNOWN,
        np.where(value == positive, TRUE, FALSE),
    )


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
