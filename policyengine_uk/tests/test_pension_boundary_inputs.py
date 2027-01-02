"""Direct split reads and fitted pensions at the April 2016 boundary."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("born,share", [(1944, 1.0000), (1955, 0.7674)])
@pytest.mark.parametrize("layout", [0, 1, -1, 2, -2])
def test_direct_split(born, share, layout):
    # (£9188.40 / 52 - £0.25) / £176.45, or £9188.40 / (52 x £230.25).
    for give_age in (False, True):
        age = {2026: 2026 - born}
        if give_age:
            age[2025] = 2025 - born
        people = {
            "p": {
                "age": age,
                "date_of_birth": {2025: born * 10000 + 601},
                "state_pension_reported": {2025: 9188.40},
            }
        }
        if layout:
            people["q"] = {
                "age": {2025: 70, 2026: 71},
                "state_pension_reported": {2025: 11973},
            }
        if layout < 0:
            people = dict(reversed(people.items()))
        groups = {"home": {"members": list(people)}}
        if abs(layout) == 2:
            groups = {key: {"members": [key]} for key in people}
        sim = Simulation(
            situation={"people": people, "benunits": groups, "households": groups}
        )
        for year in (2026, 2025):
            for name, expected in (
                ("state_pension_flat_share", share),
                ("state_pension_addon_weekly_base", 0.0000),
            ):
                value = sim.clone(clone_tax_benefit_system=False).calculate(name, year)
                assert value[list(people).index("p")] == pytest.approx(
                    expected, abs=0.0001
                )


def pensions(year, *people, homes=None):
    people = {str(i): person for i, person in enumerate(people)}
    homes = homes or [list(people)]
    groups = {f"g{i}": {"members": [str(m) for m in g]} for i, g in enumerate(homes)}
    sim = Simulation(
        situation={"people": people, "benunits": groups, "households": groups}
    )
    return sim.calculate("state_pension", year)


def additional_only(kind, year, **facts):
    """£50 a week, all of it additional pension, reported for ``year``."""
    return {
        "state_pension_reported": {year: 2600},
        "state_pension_flat_share": {year: 0},
        "state_pension_addon_weekly_base": {year: 50},
        "state_pension_split_type": {year: kind},
        **facts,
    }


@pytest.mark.parametrize("homes", [None, [[0], [1]], [[1], [0]]])
@pytest.mark.parametrize(
    "other",
    [
        {"employment_income": {2025: 20000}},
        {"age": {2025: 40}},
        {"age": {2023: 80, 2025: 82}, "date_of_birth": {2025: 19430601}},
    ],
)
def test_split_beside_somebody_without_an_age_for_the_report_year(other, homes):
    # 50 x 52 x 1.54508 / 1.51925. Without the split 2600 x 230.25 / 221.20.
    person = additional_only("NEW", 2024, age={2024: 66, 2025: 67})
    assert pensions(2025, person, other, homes=homes)[0] == pytest.approx(
        2644.2047, abs=0.001
    )
    assert pensions(2025, other, person)[1] == pytest.approx(2644.2047, abs=0.001)


@pytest.mark.parametrize(
    "kind, report_year, year, facts, expected",
    [
        # Born 1 November 1950, 65 in November 2015. Prices didn't rise in
        # 2016 and rose by 1% in 2017.
        ("BASIC", 2015, 2016, {"date_of_birth": 19501101}, 2600.0000),
        ("BASIC", 2015, 2017, {"date_of_birth": 19501101}, 2626.0000),
        ("NEW", 2024, 2025, {}, 2644.2047),
    ],
)
def test_split_reported_in_the_first_pension_year(
    kind, report_year, year, facts, expected
):
    years = range(report_year, year + 1)
    person = additional_only(
        kind,
        report_year,
        age={y: y - 1951 if facts else y - 1959 for y in years},
        gender={y: "MALE" for y in years},
        **{name: {y: value for y in years} for name, value in facts.items()},
    )
    assert pensions(year, person)[0] == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("gender,born", [("MALE", 1951), ("FEMALE", 1953)])
@pytest.mark.parametrize(
    "fraction, months, basic",
    [
        (0, 7, True),
        (0, 5, False),
        (0.625, None, True),
        (0.875, None, True),
        (0.375, None, False),
    ],
)
def test_exact_age_for_the_report_year(gender, born, fraction, months, basic):
    # Seven months before 6 October is 6 March, before the line of 6 April.
    facts = {
        "age": {2024: 2024 - born + fraction, 2025: 2025 - born},
        "gender": {2024: gender, 2025: gender},
    }
    if months is not None:
        facts["months_since_last_birthday"] = {2024: months}
    fits, other = ("BASIC", "NEW") if basic else ("NEW", "BASIC")
    result = pensions(
        2025,
        additional_only(fits, 2024, **facts),
        additional_only(other, 2024, **facts),
        homes=[[0], [1]],
    )
    # The other split can't be theirs: 2600 x 176.45 / 169.50 or 230.25 / 221.20.
    assert result == pytest.approx(
        [2644.2047, 2706.6077 if basic else 2706.3743], abs=0.001
    )


@pytest.mark.parametrize("kind, age, rate, new", [("BASIC", 76, 169.50, 176.45)])
@pytest.mark.parametrize("share", [0, 0.4, 1])
@pytest.mark.parametrize("left_out", ["flat_share", "addon_weekly_base"])
def test_type_settles_the_other_half_of_a_split(kind, age, rate, new, share, left_out):
    person = {
        "age": {2024: age, 2025: age + 1},
        "state_pension_reported": {2024: 52 * (share * rate + 50)},
        "state_pension_flat_share": {2024: share},
        "state_pension_addon_weekly_base": {2024: 50},
        "state_pension_split_type": {2024: kind},
    }
    del person[f"state_pension_{left_out}"]
    assert pensions(2025, person)[0] == pytest.approx(
        52 * (share * new + 50 * 1.54508 / 1.51925), abs=0.01
    )


@pytest.mark.parametrize("gender,born", [("MALE", 1951), ("FEMALE", 1953)])
@pytest.mark.parametrize("date_year", [2023, 2024, 2025, 2026])
def test_birth_date_entered_for_any_year(gender, born, date_year):
    # 50 x 52 x 1.54508 / 1.51925 for somebody born on 5 April. Born on
    # 6 April the basic split doesn't fit: 2600 x 230.25 / 221.20.
    people = {
        str(day): {
            "age": {year: year - born for year in range(2023, 2027)},
            "gender": {year: gender for year in range(2023, 2027)},
            "date_of_birth": {date_year: born * 10000 + 400 + day},
            "state_pension_reported": {2024: 2600},
            "state_pension_flat_share": {2024: 0},
            "state_pension_addon_weekly_base": {2024: 50},
            "state_pension_split_type": {2024: "BASIC"},
        }
        for day in (5, 6)
    }
    homes = {key: {"members": [key]} for key in people}
    sim = Simulation(
        situation={"people": people, "benunits": homes, "households": homes}
    )
    assert sim.calculate("state_pension", 2025) == pytest.approx(
        [2644.2047, 2706.3743], abs=0.001
    )


@pytest.mark.parametrize("gender,born", [("MALE", 1951), ("FEMALE", 1953)])
@pytest.mark.parametrize("report_age", [False, True])
def test_additional_only_at_boundary(gender, born, report_age):
    # Pensions Act 2014 s.1(2), Pensions Act 1995 Sch 4. A matching
    # £50 add-on rises by 1.7% (£2644.20, or 2600 x 1.54508 / 1.51925
    # with the model's five-place indices). A conflicting split falls
    # back to 2600 x 176.45 / 169.50 or 2600 x 230.25 / 221.20.
    people = {}
    expected = []
    for day in (None, 5, 6):
        for kind in ("BASIC", "NEW"):
            person = {
                "age": {2025: 2025 - born},
                "gender": {2024: gender, 2025: gender},
                "state_pension_reported": {2024: 2600},
                "state_pension_flat_share": {2024: 0},
                "state_pension_addon_weekly_base": {2024: 50},
                "state_pension_split_type": {2024: kind},
            }
            if report_age:
                person["age"][2024] = 2024 - born
            if day:
                person["date_of_birth"] = {2024: born * 10000 + 400 + day}
            people[f"{kind}{day}"] = person
            if day == 5 and kind == "NEW":
                expected.append(2706.6077)
            elif day == 6 and kind == "BASIC":
                expected.append(2706.3743)
            else:
                expected.append(2644.2047)
    homes = {key: {"members": [key]} for key in people}
    sim = Simulation(
        situation={"people": people, "benunits": homes, "households": homes}
    )
    assert sim.calculate("state_pension", 2025) == pytest.approx(expected, abs=0.001)
