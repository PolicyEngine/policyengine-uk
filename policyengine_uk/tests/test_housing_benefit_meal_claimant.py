"""Housing Benefit Regulations 2006, both schedules 1, paragraph 2."""

import pytest

from policyengine_uk import Simulation


def deductions(year, members, reverse, *, couple=True):
    # An unrelated couple with no birthday or claimant entered pays two
    # adult rates even in the presence of another family's dated entries.
    people, families, homes = {}, {}, {}
    for key, rows in [("case", members), ("control", [{"age": 19}, {"age": 16}])]:
        names = []
        for i, row in enumerate(reversed(rows) if reverse else rows):
            name = f"{key}{i}"
            names.append(name)
            people[name] = {field: {year: value} for field, value in row.items()}
        families[key] = {
            "members": names,
            "is_couple": {year: key == "control" or couple},
            "meals_included_in_rent": {year: "AT_LEAST_THREE_A_DAY"},
        }
        homes[key] = {
            "members": names,
            "rent": {year: 13000},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
        }
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    return sim.calculate("housing_benefit_meals_deduction", year)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year,other,claimant,baby,expected,control",
    [
        # 52 * (2 * 37.30 + 18.95)
        (
            2026,
            {"age": 19},
            {"age": 16, "date_of_birth": 20100406},
            True,
            4864.6000,
            3879.2000,
        ),
        # 52 * (2 * 35.95 + 18.25)
        (
            2025,
            {"age": 17, "date_of_birth": 20080406},
            {"age": 17, "date_of_birth": 20080915},
            True,
            4687.8000,
            3738.8000,
        ),
        # 82 * 37.30 + 22 * 18.95
        (
            2026,
            {"age": 16},
            {"age": 16, "date_of_birth": 20101006},
            False,
            3475.5000,
            3879.2000,
        ),
    ],
)
def test_named_claimant_pays_adult_rate(
    year, other, claimant, baby, expected, control, reverse
):
    members = [other, {**claimant, "is_housing_benefit_claimant": True}]
    if baby:
        members.append({"age": 1})
    assert deductions(year, members, reverse) == pytest.approx(
        [expected, control], abs=0.01
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "age,expected",
    [
        (16.50, 2599.1000),  # 82 * 27.90 + 22 * 14.15
        (16.01, 2186.6000),  # 52 * (27.90 + 14.15)
        (16.00, 2901.6000),  # No known birthday, 104 * 27.90
        (15.99, 2186.6000),
        (17.99, 2901.6000),
        (18.00, 2901.6000),
        (18.01, 2901.6000),
    ],
)
def test_fractional_pupil_age(age, expected, reverse):
    pupil = {"age": age, "current_education": "UPPER_SECONDARY"}
    assert deductions(
        2018, [{"age": 70}, pupil], reverse, couple=False
    ) == pytest.approx([expected, 2901.6000], abs=0.01)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("named", [False, True])
def test_equal_claimant_flags_keep_head_first(named, reverse):
    young = {"age": 16, "date_of_birth": 20100406, "is_housing_benefit_claimant": named}
    head = {"age": 19, "is_benunit_head": True, "is_housing_benefit_claimant": named}
    # 82 * 37.30 + 22 * 18.95
    assert deductions(2026, [young, head], reverse) == pytest.approx(
        [3475.5000, 3879.2000], abs=0.01
    )
