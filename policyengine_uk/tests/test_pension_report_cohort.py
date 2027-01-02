"""Household reports on either side of the pension timetable and scheme start."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def pension(person, year, partner=False):
    people = {"p": person}
    if partner:
        people["q"] = {"age": {2025: 70}, "state_pension_reported": {2025: 11973}}
    group = {"family": {"members": list(people)}}
    sim = Simulation(
        situation={"people": people, "benunits": group, "households": group}
    )
    return float(sim.calculate("state_pension", year)[0])


@pytest.mark.parametrize("report", [1990, 1991, 1994, 1995, 1996, 2001, 2002])
@pytest.mark.parametrize("year,rate", [(2015, 115.95), (2026, 184.90)])
@pytest.mark.parametrize("partner", [False, True])
def test_historical_report(report, year, rate, partner):
    age, amount = (66, 2704) if report == 1991 else (65, 2982.20)
    born = report - age
    # First available basic rate (£75.50 in 2002), plus SSCBA s.79 at 80.
    expected = round(amount * rate / 75.50 + (13 if year - born >= 80 else 0), 4)
    for gender in ("MALE", "FEMALE"):
        for dates in ("age", "birth", "both", "neither"):
            person = {
                "age": {year: year - born},
                "gender": {report: gender, year: gender},
                "state_pension_reported": {report: amount},
            }
            if dates in ("age", "both"):
                person["age"][report] = age
            if dates in ("birth", "both"):
                person["date_of_birth"] = {report: born * 10000 + 101}
            assert pension(person, year, partner) == pytest.approx(expected, abs=0.001)


def additional(report, gender, born, dates):
    year = report + 1
    age = report - born // 10000
    person = {
        "age": {report: age, year: age + 1},
        "gender": {report: gender, year: gender},
        "state_pension_reported": {report: 2600},
        "state_pension_flat_share": {report: 0},
        "state_pension_addon_weekly_base": {report: 50},
        "state_pension_split_type": {report: "BASIC"},
    }
    if dates:
        person["date_of_birth"] = dates
    return pension(person, year)


def check_additional(amount, report, expected):
    # Compound the Orders from 1 in 2010, rounding each index to five
    # places. Check both the statutory pennies and the unrounded projection.
    start, end = (1.24811, 1.25435) if report == 2020 else (1.51925, 1.54508)
    assert round(amount, 2) == expected
    assert amount == pytest.approx(round(2600 * end / start, 4), abs=0.001)


@pytest.mark.parametrize("report,expected", [(2020, 2613.0000), (2024, 2644.2000)])
def test_dated_additional_pension(report, expected):
    # £50 x 52 x the price increase (1.005 or 1.017).
    amount = additional(report, "MALE", 19510101, {report: 19510101})
    check_additional(amount, report, expected)


@pytest.mark.parametrize("gender,birth_year", [("MALE", 1951), ("FEMALE", 1953)])
@pytest.mark.parametrize("day", [5, 6])
@pytest.mark.parametrize("years", [(2024,), (2025,), (2024, 2025), ()])
def test_scheme_boundary(gender, birth_year, day, years):
    born = birth_year * 10000 + 400 + day
    # Pensions Act 2014 s.1(2), Pensions Act 1995 Sch 4. Without a date
    # both schemes fit the age, so the BASIC add-on gets £50 x 52 x 1.017.
    # A dated NEW pension ignores that split and pays £2600 x 230.25 / 221.20.
    amount = additional(2024, gender, born, dict.fromkeys(years, born))
    if not years or day == 5:
        check_additional(amount, 2024, 2644.2000)
    else:
        assert amount == pytest.approx(2706.3743, abs=0.001)


def test_current_birth_date_wins():
    dates = {2024: 19510405, 2025: 19510406}
    assert additional(2024, "MALE", 19510405, dates) == pytest.approx(
        2706.3743, abs=0.001
    )


def test_split_before_timetable():
    # Half of the first available basic rate becomes half of £115.95.
    person = {
        "age": {1994: 65, 2015: 86},
        "state_pension_reported": {1994: 75.50 * 26},
        "state_pension_flat_share": {1994: 0.5},
        "state_pension_addon_weekly_base": {1994: 0},
        "state_pension_split_type": {1994: "BASIC"},
    }
    assert pension(person, 2015) == pytest.approx(3027.7000, abs=0.001)


@pytest.mark.parametrize("age,expected", [(None, 0.0000), (81, 9627.8000)])
def test_birth_does_not_supply_entitlement_age(age, expected):
    # Only an eligible person receives (£184.90 + £0.25) x 52.
    person = {
        "date_of_birth": {2025: 19450501},
        "state_pension_reported": {2025: 9188.40},
    }
    if age:
        person["age"] = {2026: age}
    assert pension(person, 2026) == pytest.approx(expected, abs=0.001)


def test_conflicting_current_age_keeps_its_cohort():
    # Age 73 in 2025 puts this man on the new pension, £2600 x 230.25 / 221.20.
    person = {
        "age": {2024: 73, 2025: 73},
        "gender": {2024: "MALE", 2025: "MALE"},
        "date_of_birth": {2024: 19510101},
        "state_pension_reported": {2024: 2600},
    }
    assert pension(person, 2025) == pytest.approx(2706.3743, abs=0.001)
