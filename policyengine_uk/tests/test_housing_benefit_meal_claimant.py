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
        [expected, control], abs=0.001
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
    ) == pytest.approx([expected, 2901.6000], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("named", [False, True])
def test_equal_claimant_flags_keep_head_first(named, reverse):
    young = {"age": 16, "date_of_birth": 20100406, "is_housing_benefit_claimant": named}
    head = {"age": 19, "is_benunit_head": True, "is_housing_benefit_claimant": named}
    # 82 * 37.30 + 22 * 18.95
    assert deductions(2026, [young, head], reverse) == pytest.approx(
        [3475.5000, 3879.2000], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year,age,partner,meals,expected",
    [
        # Sch 1 para 2(2): 52 * (38.60 + 19.60), even below 16.
        (2027, 15.99, 16.01, "AT_LEAST_THREE_A_DAY", 3026.4000),
        (2027, 16.00, 16.01, "AT_LEAST_THREE_A_DAY", 3026.4000),
        (2027, 16.01, 16.01, "AT_LEAST_THREE_A_DAY", 3026.4000),
        # April birthday or midpoint estimate: 82 * 38.60 + 22 * 19.60.
        (2027, 15.99, 16.50, "AT_LEAST_THREE_A_DAY", 3596.4000),
        (2027, 15.99, 16.00, "AT_LEAST_THREE_A_DAY", 3596.4000),
        # Para 2(3): 52 * (24.90 + 12.45).
        (2026, 15.99, 16.01, "FEWER_THAN_THREE_A_DAY", 1942.2000),
        # Para 2(5): 104 * 4.50.
        (2026, 15.99, 16.01, "BREAKFAST_ONLY", 468.0000),
    ],
)
def test_claimant_rate_across_sixteenth_birthday(
    year, age, partner, meals, expected, reverse
):
    names = ["claimant", "partner"]
    if reverse:
        names.reverse()
    ages = {"claimant": age, "partner": partner, "other": 15.99}
    people = {
        name: {
            "age": {year: ages[name]},
            "is_housing_benefit_claimant": {year: name == "claimant"},
            "is_claimant_or_partner": {year: True},
        }
        for name in [*names, "other"]
    }
    families = {
        "couple": {
            "members": names,
            "is_couple": {year: True},
            "meals_included_in_rent": {year: meals},
        },
        "control": {
            "members": ["other"],
            "meals_included_in_rent": {year: "AT_LEAST_THREE_A_DAY"},
        },
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": families,
            "households": {"home": {"members": list(people)}},
        }
    )
    # Para 2(2)(a): the sole claimant pays 52 * 38.60 or 52 * 37.30.
    control = 2007.2000 if year == 2027 else 1939.6000
    assert sim.calculate("housing_benefit_meals_deduction", year) == pytest.approx(
        [expected, control], abs=0.001
    )


def test_single_claimant_under_sixteen():
    # Para 2(2): 52 * 38.60 for the claimant, 104 * 38.60 for the control.
    single = {"age": 15.99, "is_housing_benefit_claimant": True}
    assert deductions(2027, [single], False, couple=False) == pytest.approx(
        [2007.2000, 4014.4000], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year,head,partner,named,meals,expected",
    [
        # Para 2(2): 52 * (adult + child) for an October birthday.
        (2015, 15.99, 16.01, False, "AT_LEAST_THREE_A_DAY", 2103.4000),
        (2026, 15.99, 16.01, False, "AT_LEAST_THREE_A_DAY", 2925.0000),
        (2027, 15.99, 16.01, False, "AT_LEAST_THREE_A_DAY", 3026.4000),
        (2027, 15.99, 16.01, True, "AT_LEAST_THREE_A_DAY", 3026.4000),
        # April birthday or midpoint: 82 * 38.60 + 22 * 19.60.
        (2027, 15.99, 16.50, False, "AT_LEAST_THREE_A_DAY", 3596.4000),
        (2027, 15.99, 16.00, False, "AT_LEAST_THREE_A_DAY", 3596.4000),
        # No unique name, head at least 16 and no known birthday: keep 104 * 38.60.
        (2027, 16.00, 16.00, False, "AT_LEAST_THREE_A_DAY", 4014.4000),
        (2027, 16.01, 16.00, False, "AT_LEAST_THREE_A_DAY", 4014.4000),
        (2027, 17.99, 16.00, False, "AT_LEAST_THREE_A_DAY", 4014.4000),
        (2027, 18.00, 16.00, False, "AT_LEAST_THREE_A_DAY", 4014.4000),
        (2027, 18.01, 16.00, False, "AT_LEAST_THREE_A_DAY", 4014.4000),
        # Paras 2(3) and (5): 52 * (25.75 + 12.90) and 104 * 4.50.
        (2027, 15.99, 16.01, False, "FEWER_THAN_THREE_A_DAY", 2009.8000),
        (2026, 15.99, 16.01, False, "BREAKFAST_ONLY", 468.0000),
    ],
)
def test_ranked_head_meal_rate(year, head, partner, named, meals, expected, reverse):
    names = ["head", "partner"]
    if reverse:
        names.reverse()
    people = {
        name: {
            "age": {year: head if name == "head" else partner},
            "is_benunit_head": {year: name == "head"},
            "is_claimant_or_partner": {year: True},
            "is_housing_benefit_claimant": {year: named},
            "date_of_birth": {year: 0},
        }
        for name in names
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": names,
                    "is_couple": {year: True},
                    "meals_included_in_rent": {year: meals},
                }
            },
            "households": {"home": {"members": names}},
        }
    )
    assert sim.calculate("housing_benefit_meals_deduction", year) == pytest.approx(
        [expected], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "birthday,expected",
    [
        # Para 2(4): midpoint or day before Monday, 134 adult + 22 child.
        (0, 5603.6000),
        (20110905, 5603.6000),
        # On or after that Monday, 104 adult + 52 child.
        (20110906, 5033.6000),
        (20110907, 5033.6000),
        (20111006, 5033.6000),
    ],
)
def test_non_partner_meal_birthday(birthday, expected, reverse):
    members = [
        {"age": 19, "is_claimant_or_partner": True},
        {
            "age": 17,
            "date_of_birth": 20100910,
            "is_housing_benefit_claimant": True,
            "is_claimant_or_partner": True,
        },
        {"age": 16, "is_claimant_or_partner": False, "date_of_birth": birthday},
    ]
    assert deductions(2027, members, reverse) == pytest.approx(
        [expected, 4014.4000], abs=0.001
    )


def test_unnamed_single_claimant():
    single = {"age": 15.99, "is_claimant_or_partner": True}
    # Para 2(2)(a): 52 * 38.60.
    assert deductions(2027, [single], False, couple=False) == pytest.approx(
        [2007.2000, 4014.4000], abs=0.001
    )
