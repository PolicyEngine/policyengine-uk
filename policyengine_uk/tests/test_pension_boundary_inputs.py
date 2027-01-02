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
