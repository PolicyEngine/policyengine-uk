"""Report-year regressions using annual situations."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def household(year, *people):
    names = [str(i) for i in range(len(people))]
    return Simulation(
        situation={
            "people": dict(zip(names, people)),
            "benunits": {"family": {"members": names}},
            "households": {"home": {"members": names, "region": {year: "LONDON"}}},
        }
    )


def test_two_split_years():
    def partner(year, report, addon):
        return {
            "age": {2025: 70},
            "state_pension_reported": {year: report},
            "state_pension_flat_share": {year: 0.5},
            "state_pension_addon_weekly_base": {year: addon},
            "state_pension_split_type": {year: "NEW"},
        }

    sim = household(2026, partner(2025, 7286.50, 25), partner(2026, 6793.80, 10))
    # £25 is inherited deferral pension (2014 Act s9). SI 2026/148 art
    # 6(1) gives £241.30 / 2 = £120.65. Article 6(3)(a) raises
    # the add-on by 3.8%: £25 * 1.038 = £25.95, giving £146.60 a week.
    first, second = sim.calculate("state_pension", 2026)
    assert first / 52 == pytest.approx(146.6000, abs=0.001)
    assert second == pytest.approx(6793.8000, abs=0.001)


@pytest.mark.parametrize(
    "year,age,report,partner,expected",
    [
        # Full basic rate plus s.79 addition: (184.90 + 0.25) * 52.
        (2009, {2009: 70, 2026: 87}, 4953, False, [9627.8000]),
        (2014, {2014: 70, 2026: 82}, 5881.20, True, [9627.8000, 0]),
        # Fixed age 70 gives NEW in 2026. Use 5881.20 * 241.30 / 155.65.
        (2014, {2014: 70}, 5881.20, False, [9117.4659]),
    ],
)
def test_early_report(year, age, report, partner, expected):
    people = [{"age": age, "state_pension_reported": {year: report}}]
    if partner:
        people.append({"age": {2026: 68}})
    sim = household(2026, *people)
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize(
    "age,birth,report,expected",
    [
        (71, {2025: 19550601}, 11973, 12547.6000),
        # Remove £13 before multiplying by 184.90 / 176.45, then restore it.
        (82, {}, 273, 285.4511),
        (82, {2026: 19440601}, 9188.40, 9627.8000),
    ],
)
def test_age_only_in_calculation_year(age, birth, report, expected):
    person = {"age": {2026: age}, "state_pension_reported": {2025: report}}
    if birth:
        person["date_of_birth"] = birth
    sim = household(2026, person)
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(expected, abs=0.001)


OLD_BASIC = {
    "age": {2025: 79, 2026: 80},
    "state_pension_reported": {2025: 176.45 * 52},
}
OLD_BASIC_BY_BIRTH = {
    "age": {2026: 82},
    "date_of_birth": {2025: 19440601},
    "state_pension_reported": {2025: (176.45 + 0.25) * 52},
}
EARLIER_AGE = {
    "age": {2024: 80},
    "state_pension_reported": {2025: (176.45 + 0.25) * 52},
}
# Turned 81 by 6 October 2025. The age for 2024 says nothing about 2025.
EARLIER_AGE_AND_BIRTH = {**EARLIER_AGE, "date_of_birth": {2025: 19440601}}
NEW = {"age": {2025: 70}, "state_pension_reported": {2025: 230.25 * 52}}
NEW_BY_BIRTH = {
    "age": {2026: 71},
    "date_of_birth": {2025: 19550601},
    "state_pension_reported": {2025: 230.25 * 52},
}
ADDITIONAL = {
    "age": {2025: 78},
    "state_pension_reported": {2025: 50 * 52},
    "state_pension_flat_share": {2025: 0},
    "state_pension_addon_weekly_base": {2025: 50},
    "state_pension_split_type": {2025: "BASIC"},
}
WORKER = {"age": {2026: 40}}


@pytest.mark.parametrize(
    "ages,birth,weekly",
    [
        # 79 on 6 October 2025, so the 25p in the report is extra pension and
        # rises by 3.8%. The 25p for being 80 comes on top in 2026.
        ({2024: 78, 2026: 80}, 19451007, 184.90 + 0.25 * 1.038 + 0.25),
        # 80 that day, so the 25p in the report is the one that never rises.
        ({2024: 79, 2026: 81}, 19451006, 184.90 + 0.25),
    ],
)
def test_birth_date_beats_an_earlier_age(ages, birth, weekly):
    sim = Simulation(
        situation={
            "people": {
                "pensioner": {
                    "age": ages,
                    "date_of_birth": {2025: birth},
                    "state_pension_reported": {2025: 176.70 * 52},
                }
            }
        }
    )
    assert sim.calculate("state_pension", 2026)[0] / 52 == pytest.approx(
        weekly, abs=0.001
    )


@pytest.mark.parametrize("one_home", [False, True])
@pytest.mark.parametrize("backwards", [False, True])
@pytest.mark.parametrize(
    "people,weekly",
    [
        # SI 2026/148: £184.90 basic, 25p from 80, £241.30 new, and 3.8% on
        # £50 of additional pension.
        ((OLD_BASIC, OLD_BASIC_BY_BIRTH), (185.15, 185.15)),
        ((EARLIER_AGE, OLD_BASIC_BY_BIRTH), (185.15, 185.15)),
        ((EARLIER_AGE_AND_BIRTH,), (185.15,)),
        ((EARLIER_AGE_AND_BIRTH, NEW, WORKER), (185.15, 241.30, 0)),
        ((ADDITIONAL, NEW_BY_BIRTH, NEW, WORKER), (51.90, 241.30, 241.30, 0)),
        (
            (OLD_BASIC, EARLIER_AGE, OLD_BASIC_BY_BIRTH, NEW_BY_BIRTH, NEW, WORKER),
            (185.15, 185.15, 185.15, 241.30, 241.30, 0),
        ),
    ],
)
def test_birth_date_without_an_age_beside_others(people, weekly, backwards, one_home):
    # A birth date for the report year whose age comes only a year later must
    # not be held against the default age of 40 because somebody else has none.
    if backwards:
        people, weekly = people[::-1], weekly[::-1]
    if one_home:
        # Beside somebody with an age for 2026, one left out there counts as 40.
        people = [
            {**person, "age": {**ages, 2026: ages[max(ages)] + 2026 - max(ages)}}
            for person in people
            for ages in [person["age"]]
        ]
    names = [str(i) for i in range(len(people))]
    units = {name: {"members": [name]} for name in names}
    homes = {"home": {"members": names}} if one_home else units
    sim = Simulation(
        situation={
            "people": dict(zip(names, people)),
            "benunits": units,
            "households": {
                name: {**home, "region": {2026: "LONDON"}}
                for name, home in homes.items()
            },
        }
    )
    assert (sim.calculate("state_pension", 2026) / 52).tolist() == pytest.approx(
        weekly, abs=0.001
    )


def report_2025(born, ages, dated):
    amount = {1944: 9188.40, 1946: 9175.40, 1955: 11973.00}[born]
    person = {
        "age": {year: year - born for year in ages},
        "state_pension_reported": {2025: amount},
    }
    if dated:
        person["date_of_birth"] = {dated: born * 10000 + 601}
    # SI 2026/148: £184.90 and 25p from 80, or £241.30.
    return person, 241.30 if born == 1955 else 185.15


@pytest.mark.parametrize("rebuilt", [False, True])
@pytest.mark.parametrize("backwards", [False, True])
@pytest.mark.parametrize(
    "people",
    [
        [(1946, [2024, 2026], 2026), (1946, [2025, 2026], None)],
        [(1946, [2025, 2026], 2026), (1955, [2024], None)],
        [(1955, [2024, 2026], 2026), (1944, [2025], None)],
        # A date for a later year has nothing to say about 2026.
        [(1946, [2024, 2026], 2027), (1944, [2025, 2026], None)],
        [
            (1955, [2024], None),
            (1944, [2025], None),
            (1955, [2026], None),
            (1946, [2025, 2026], 2026),
        ],
        [
            (1944, [2025, 2026], 2026),
            (1955, [2025, 2026], 2026),
            (1955, [2024, 2026], 2026),
            (1944, [2025], None),
            (1946, [2026], 2026),
            (1955, [2026], 2026),
        ],
    ],
)
def test_separate_homes_with_ages_for_different_years(people, backwards, rebuilt):
    """A home's entries don't stop the calculation of another home."""
    homes = [report_2025(*person) for person in people]
    if backwards:
        homes.reverse()
    units = {str(i): {"members": [str(i)]} for i in range(len(homes))}
    situation = {
        "people": {str(i): person for i, (person, _) in enumerate(homes)},
        "benunits": units,
        "households": {
            i: {**home, "region": {2026: "LONDON"}} for i, home in units.items()
        },
    }
    if rebuilt:
        template = Simulation(situation={"people": {"one": {"age": {2026: 35}}}})
        sim = template.clone(clone_tax_benefit_system=False)
        sim.build_from_situation(situation)
        sim.input_variables = sim.get_known_variables()
        sim.calculated_periods = []
    else:
        sim = Simulation(situation=situation)
    assert np.isfinite(sim.calculate("household_net_income", 2026)).all()
    assert (sim.calculate("state_pension", 2026) / 52).tolist() == pytest.approx(
        [weekly for _, weekly in homes], abs=0.001
    )


def test_an_entered_birth_date_still_has_to_fit_the_age():
    person = {
        "age": {2025: 81, 2026: 82},
        "date_of_birth": {2025: 19850406},
        "state_pension_reported": {2025: 9188.40},
    }
    with pytest.raises(ValueError, match="19850406 is aged 40 on 6 October 2025"):
        household(2026, person).calculate("state_pension", 2026)


@pytest.mark.parametrize(
    "year,expected",
    [
        (2015, 2600.0000),  # No rise, £50 * 52 for the year.
        (2020, 50.2500),  # SI 2021/162: £50 * 1.005 a week (0.5%).
        (2024, 50.8500),  # SI 2025/295 art 4: £50 * 1.017 a week (1.7%).
    ],
)
def test_additional_pension_only(year, expected):
    sim = household(
        year + 1,
        {
            "age": {year: 78},
            "state_pension_type": {year: "BASIC"},
            "state_pension_reported": {year: 2600},
            "state_pension_flat_share": {year: 0},
            "state_pension_addon_weekly_base": {year: 50},
            "state_pension_split_type": {year: "BASIC"},
        },
    )
    annual = sim.calculate("state_pension", year + 1)[0]
    amount = annual if year == 2015 else annual / 52
    assert amount == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("half", ["flat_share", "addon_weekly_base"])
def test_incomplete_split_in_previous_year(half):
    person = {"age": {2025: 70}, "state_pension_reported": {2025: 11973}}
    given = {**person, f"state_pension_{half}": {2025: 1}}
    whole = {
        **person,
        "state_pension_reported": {2025: 7286.5},
        "state_pension_flat_share": {2025: 0.5},
        "state_pension_addon_weekly_base": {2025: 25},
        "state_pension_split_type": {2025: "NEW"},
    }
    # Half a split is left out a year later, beside a whole one too:
    # £241.30 a week, and £241.30 / 2 + £25 * 1.038.
    for people, expected in (
        ([given], [241.3000]),
        ([given, whole], [241.3000, 146.6000]),
        ([whole, given], [146.6000, 241.3000]),
    ):
        sim = household(2026, *people)
        with pytest.warns(UserWarning, match="only one of its two amounts"):
            pension = sim.calculate("state_pension", 2026)
        assert pension / 52 == pytest.approx(expected, abs=0.001)
        assert np.isfinite(sim.calculate("household_net_income", 2026)).all()
    # The year of the report itself still asks for both.
    with pytest.raises(ValueError, match="must be supplied for 2025"):
        household(2025, given).calculate("state_pension", 2025)


def test_carried_weeks_use_the_projected_rate():
    sim = household(
        2026,
        {
            "age": {2025: 70},
            "state_pension_reported": {2025: 11973},
            "state_pension_weeks_deferred": {2025: 52},
        },
    )
    # Pensions Act 2014 s17(4), (6): £230.25 * 52 / 900 rounds to
    # £13.30. £13.30 * 1.038 rounds to £13.81. (241.30 + 13.81) * 52.
    assert sim.calculate("state_pension", 2026)[0] == pytest.approx(
        13265.7200, abs=0.001
    )


@pytest.mark.parametrize("replacement", [0, 5000])
def test_later_write_replaces_an_omitted_report(replacement):
    sim = household(
        2026,
        {"age": {2025: 70}, "state_pension_reported": {2025: 11973}},
        {"age": {2025: 70}, "state_pension_reported": {2026: 9000}},
    )
    # SI 2026/148 art 6(1): £241.30 * 52 until A supplies a new total.
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [12547.6000, 9000.0000], abs=0.001
    )
    sim.set_input("state_pension_reported", 2026, [replacement, 9000])
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [replacement, 9000.0000], abs=0.001
    )
