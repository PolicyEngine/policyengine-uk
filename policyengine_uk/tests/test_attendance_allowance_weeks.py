"""SSCBA 1992 ss. 64–65 and Schedule 4 Part III, April 2026."""

import pytest

from policyengine_uk.tests.test_attendance_allowance_conditions import higher, simulate


def test_attendance_allowance_after_four_weeks_of_pip():
    # Four weeks of mobility PIP at £30.30, then 48 at £114.60.
    people = [
        higher(70, pip_m=121.20, attendance_allowance_weeks=48),
        higher(70, pip_m=121.20),
        higher(70),
    ]
    result = simulate(people, 2026).calculate("attendance_allowance", 2026)
    assert list(result) == pytest.approx([5500.80, 0, 5959.20], abs=0.01)


def test_weeks_are_bounded_and_still_require_age_and_category():
    people = [higher(70, attendance_allowance_weeks=n) for n in (-1, 0, 1, 52, 53)] + [
        higher(60, attendance_allowance_weeks=48),
        {"age": 70, "attendance_allowance_weeks": 48},
        {"age": 70, "aa_category": "LOWER", "attendance_allowance_weeks": 20},
    ]
    result = simulate(people, 2026).calculate("attendance_allowance", 2026)
    assert list(result) == pytest.approx(
        [0, 0, 114.60, 5959.20, 5959.20, 0, 0, 20 * 76.70], abs=0.01
    )


def test_northern_ireland_weeks_apply_only_in_the_year_entered():
    # NI SSCBA s.64(1A): four weeks at £30.30 leave 48 for AA.
    person = higher(70, pip_m=121.20, attendance_allowance_weeks=48)
    sim = simulate([person], 2026, regions=["NORTHERN_IRELAND"])
    sim.set_input("pip_m", 2027, [121.20])
    assert sim.calculate("attendance_allowance", 2026)[0] == pytest.approx(
        5500.80, abs=0.01
    )
    assert sim.calculate("attendance_allowance", 2027)[0] == pytest.approx(0, abs=0.01)
