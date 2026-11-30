from functools import partial

import numpy as np
from numpy.testing import assert_array_equal
import pytest
from policyengine_core.periods import period

from policyengine_uk.utils import dates


def test_grid_starts_on_the_sixth_and_crosses_calendar_years():
    december = dates.grid_month(2024, 12)
    assert december == 24_299
    assert dates.grid_month(2025, 1) == 24_300
    assert_array_equal(
        dates.grid_months_to_yyyymmdd([december, december + 0.5, december + 1]),
        [20241206, 20241222, 20250106],
    )
    assert dates.grid_months_to_yyyymmdd([]).size == 0


def test_month_arithmetic_clips_to_the_last_day_of_the_target_month():
    assert_array_equal(
        dates.add_months_to_yyyymmdd(
            [20240131, 20240331, 20240229, 20250106], [1, -1, 12, 0]
        ),
        [20240229, 20240229, 20250228, 20250106],
    )
    assert dates.add_months_to_yyyymmdd([], -1).size == 0


def test_fractional_ages_override_birthday_offsets_and_whole_ages_bound_them():
    assert_array_equal(
        dates.exact_age_in_months([0, 3, 4.5, 5, 6], [-1, 2, 9, 12, 0]),
        [0, 38, 54, 71.9999, 72],
    )
    assert dates.exact_age_in_months([], []).size == 0


def _person_input(age, months, dob, variable, _):
    return {"age": age, "months_since_last_birthday": months, "date_of_birth": dob}[
        variable
    ]


def test_birth_readers_keep_fractional_instants_and_use_supplied_dates():
    year = period("2025")
    person = partial(_person_input, [3.5, 3, 3], [0, 0, 0], [0, 20220705, 20221006])
    # From 6 October, six months back is 6 April. The other dates are explicit.
    assert_array_equal(dates.birth_day(person, year), [20220406, 20220705, 20221006])
    assert_array_equal(
        dates.birth_instant(person, year),
        [24_267, 24_269 + 29 / 30, 24_273],
    )
    partial_day = partial(_person_input, [3], [0.5], [20220921])
    assert dates.birth_instant(partial_day, year)[0] == 24_272.5
    assert dates.birth_day(partial(_person_input, [], [], []), year).size == 0


@pytest.mark.parametrize(
    "dob, message",
    [(-1, "calendar date"), (20220230, "calendar date"), (20211006, "aged 4")],
)
def test_birth_instant_rejects_impossible_dates_and_mismatched_ages(dob, message):
    with pytest.raises(ValueError, match=message):
        dates.birth_instant(partial(_person_input, [3], [0], [dob]), period("2025"))


def test_term_starts_end_in_the_next_calendar_year():
    assert dates.term_starts(2024) == (20240401, 20240901, 20250101)
