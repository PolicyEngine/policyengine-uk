"""Annual reports, with the rates in SI 2026/148 and their predecessors."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.state_pension import StatePensionSplitIgnoredWarning


def pensions(people):
    names = list(people)
    groups = {"couple": {"members": names[:2]}, "other": {"members": names[2:]}}
    return Simulation(
        situation={"people": people, "benunits": groups, "households": groups}
    )


def test_a_component_of_the_report_year_replaces_its_split_later_too():
    person = {
        "age": {2024: 75},
        "state_pension_type": {2024: "BASIC"},
        "state_pension_reported": {2024: 8_320},
        "state_pension_flat_share": {2024: 0.5},
    }

    def pension(**entries):
        sim = Simulation(
            situation={
                "people": {"person": {**person, **entries}},
                "benunits": {"family": {"members": ["person"]}},
                "households": {"home": {"members": ["person"]}},
            }
        )
        return [
            float(sim.calculate("basic_state_pension", year)[0])
            for year in (2024, 2025)
        ]

    # Half a split alone is refused. Beside a component it is ignored in the
    # year of the report and in the next one.
    with pytest.raises(ValueError, match="must be supplied for 2024"):
        pension()
    with pytest.warns(StatePensionSplitIgnoredWarning):
        given = pension(additional_state_pension={2024: 0})
    del person["state_pension_flat_share"]
    assert given == pension(additional_state_pension={2024: 0})
    assert given[1] > given[0]


@pytest.mark.parametrize("reverse", [False, True])
def test_partner_reports_in_another_year(reverse):
    pair = [
        ("a", {"age": {2025: 70}, "state_pension_reported": {2025: 11973}}),
        ("b", {"age": {2025: 70}, "state_pension_reported": {2026: 9000}}),
    ]
    expected = [241.30 * 52, 9000]
    if reverse:
        pair.reverse()
        expected.reverse()
    sim = pensions(
        {
            **dict(pair),
            "c": {
                "age": {2025: 78},
                "state_pension_reported": {2025: 10995.40},
                "state_pension_increase_in_payment": {2025: 520},
            },
        }
    )
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        expected + [(184.90 + 35 * 1.038) * 52], abs=0.001
    )


@pytest.mark.parametrize(
    "year,age,old,new,prices",
    [
        (2025, 70, 230.25, 241.30, 1.038),
        (2025, 78, 176.45, 184.90, 1.038),
        (2016, 70, 155.65, 241.30, 1.39211233),
        (2016, 78, 119.30, 184.90, 1.39211233),
    ],
)
def test_full_rate_boundary(year, age, old, new, prices):
    # 2017-26 September factors, starting with 1.01 and ending with 1.038.
    amounts = [old * 52 + delta for delta in (-0.01, 0, 0.01)]
    sim = pensions(
        {
            str(i): {"age": {year: age}, "state_pension_reported": {year: amount}}
            for i, amount in enumerate(amounts)
        }
    )
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [amounts[0] * new / old, new * 52, new * 52 + 0.01 * prices], abs=0.001
    )


def test_old_pension_and_replacements():
    sim = pensions(
        {
            "old": {
                "age": {2015: 81, 2025: 91, 2026: 92},
                "state_pension_reported": {2015: 6562.40},
                "state_pension_increase_in_payment": {2015: 520},
            },
            "zero": {
                "age": {2025: 70, 2026: 71},
                "state_pension_reported": {2025: 9000, 2026: 0},
            },
            "new": {
                "age": {2025: 70, 2026: 71},
                "state_pension_reported": {2025: 11973, 2026: 9000},
            },
        }
    )
    # The 25p was already in the report. September 2015 gave no rise.
    prices = 1.01 * 1.03 * 1.024 * 1.017 * 1.005 * 1.031 * 1.101 * 1.067 * 1.017 * 1.038
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [(184.90 + 0.25) * 52 + 520 * prices, 0, 9000], abs=0.001
    )


def test_supplied_split_below_full_rate():
    sim = pensions(
        {
            "a": {
                "age": {2025: 70},
                "state_pension_reported": {2025: (230.25 / 2 + 25) * 52},
                "state_pension_flat_share": {2025: 0.5},
                "state_pension_addon_weekly_base": {2025: 25},
                "state_pension_split_type": {2025: "NEW"},
            },
            "b": {"age": {2025: 70}, "state_pension_reported": {2026: 9000}},
            "c": {"age": {2025: 70}, "state_pension_reported": {2025: 13000}},
        }
    )
    assert sim.calculate("state_pension", 2026).tolist() == pytest.approx(
        [(241.30 / 2 + 25.95) * 52, 9000, 12547.60 + (13000 - 11973) * 1.038],
        abs=0.001,
    )
