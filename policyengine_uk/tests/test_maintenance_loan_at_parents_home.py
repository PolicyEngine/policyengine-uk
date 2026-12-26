"""Student Support Regulations 2011, regs 80A, 80B, 90 and Schedule 4."""

import pytest

from policyengine_uk import Simulation

HOME = "LIVING_WITH_PARENTS"
ARRANGEMENT = "maintenance_loan_living_arrangement"
INCOME = "maintenance_loan_household_income"


def person(age, pay=0, **inputs):
    return {
        key: {2024: value}
        for key, value in dict(age=age, employment_income=pay, **inputs).items()
    }


def family(*units, region="NORTH_WEST", tenure=None):
    people = {name: data for unit in units for name, data in unit.items()}
    home = {"members": list(people), "region": {2024: region}}
    # The input-frame round trip needs numeric identifiers for each entity.
    for index, data in enumerate(people.values(), 1):
        data["person_id"] = {2024: index}
    home["household_id"] = {2024: 1}
    if tenure:
        home["tenure_type"] = {2024: tenure}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                str(i): {"members": list(unit), "benunit_id": {2024: i}}
                for i, unit in enumerate(units, 1)
            },
            "households": {"home": home},
        }
    )


def both_parents(pay=0, **inputs):
    return dict(
        father=person(48, 30_000),
        mother=person(46, 20_000),
        student=person(19, pay, in_HE=True, **inputs),
    )


def test_a_student_in_one_family_with_both_parents_gets_the_at_home_rate():
    sim = family(both_parents())
    # £8,610 less one pound for each complete £6.91 over £25,000.
    assert sim.calculate("maintenance_loan", 2024)[2] == 4_993


def test_separate_family():
    parents = both_parents()
    student = parents.pop("student")
    assert (
        family(parents, dict(student=student)).calculate("maintenance_loan", 2024)[2]
        == 4_993
    )


@pytest.mark.parametrize(
    "tenure", ["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"]
)
@pytest.mark.parametrize("age", [50, 55, 56, 60])
@pytest.mark.parametrize("entered", [False, True])
def test_parent_on_45000(age, tenure, entered):
    sim = family(
        dict(parent=person(age, 45_000)),
        dict(
            student=person(20, in_HE=True, **({ARRANGEMENT: HOME} if entered else {}))
        ),
        tenure=tenure,
    )
    counted = entered or (age <= 55 and tenure == "OWNED_OUTRIGHT")
    assert sim.calculate(INCOME, 2024)[1] == (45_000 if counted else 0)
    # 8,610 - floor(20,000 / 6.91)
    assert sim.calculate("maintenance_loan", 2024)[1] == (5_716 if counted else 10_227)


@pytest.mark.parametrize("entered", [False, True])
def test_lone_mother(entered):
    sim = family(
        dict(grandmother=person(48, 45_000)),
        dict(
            student=person(
                20,
                in_HE=True,
                is_parent=True,
                **({ARRANGEMENT: HOME} if entered else {}),
            ),
            child=person(1),
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == 0
    assert sim.calculate("maintenance_loan", 2024)[1] == (10_158 if entered else 11_658)


@pytest.mark.parametrize("age,expected", [(24, 5716), (25, 8610)])
def test_independence(age, expected):
    sim = family(
        dict(parent=person(65, 45_000)),
        dict(student=person(age, in_HE=True, maintenance_loan_living_arrangement=HOME)),
    )
    assert sim.calculate("maintenance_loan", 2024)[1] == expected


def test_student_couple_alone():
    sim = family(dict(first=person(22, in_HE=True), second=person(23, in_HE=True)))
    assert sim.calculate("maintenance_loan", 2024).tolist() == [10_227, 10_227]


def test_entry_for_only_one_student():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(first=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        dict(second=person(21, in_HE=True)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate(INCOME, 2024).tolist()[1:] == [45_000, 0]
    assert sim.calculate("maintenance_loan", 2024).tolist()[1:] == [5_716, 10_227]


@pytest.mark.parametrize(
    "older,younger,expected",
    [(60, 50, 45_000), (70, 60, 50_000), (60, 34, 50_000), (60, 35, 45_000)],
)
def test_prefer_existing_eligible_family_then_oldest(older, younger, expected):
    sim = family(
        dict(first=person(older, 50_000)),
        dict(second=person(younger, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate(INCOME, 2024)[2] == expected


def test_shared_rental():
    sim = family(
        dict(first=person(32, 45_000)),
        dict(second=person(28)),
        dict(student=person(20, in_HE=True)),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[2] == 10_227


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_other_nations(region):
    sim = family(both_parents(), region=region)
    assert sim.calculate("maintenance_loan", 2024)[2] == 0


@pytest.mark.parametrize(
    "pay,inputs,expected",
    [
        (0, {}, 4993),
        (1, {}, 10_227 - 2_500_100 // 684),
        (8_000, {}, 5403),
        (0, {"self_employment_income": 8_000}, 5403),
        (0, {"trading_loss": 8_000}, 4993),
        (8_000, {INCOME: 50_000}, 4993),
    ],
)
def test_student_earnings(pay, inputs, expected):
    sim = family(both_parents(pay, **inputs))
    assert sim.calculate("maintenance_loan", 2024)[2] == expected


@pytest.mark.parametrize("pay", [1, 8000])
def test_entered_home_with_pay(pay):
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(
            student=person(
                20, pay, in_HE=True, maintenance_loan_living_arrangement=HOME
            )
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == pay
    assert sim.calculate("maintenance_loan", 2024)[1] == 8610


def test_stored_entry():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
    )
    saved = sim.to_input_dataframe()
    saved.attrs["policyengine_uk.data_year"] = 2024
    for copy in (sim.clone(), sim.get_branch("child"), Simulation(dataset=saved), sim):
        assert copy.calculate(INCOME, 2024)[1] == 45_000
        assert copy.calculate(INCOME, 2025)[1] == 0


@pytest.mark.parametrize("couple", [False, True])
def test_same_family_in_rented_home(couple):
    members = both_parents()
    if not couple:
        members = dict(parent=person(48, 50_000), student=members["student"])
    sim = family(members, tenure="RENT_PRIVATELY")
    assert sim.calculate("maintenance_loan", 2024)[-1] == 4993


def test_partner_in_parents_home():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(
            student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME),
            partner=person(22, 15_000),
        ),
    )
    assert sim.calculate(INCOME, 2024)[1] == 15_000
    assert sim.calculate("maintenance_loan", 2024)[1] == 8610


def test_shared_income_for_grants():
    sim = family(
        dict(parent=person(60, 45_000)),
        dict(student=person(20, in_HE=True, maintenance_loan_living_arrangement=HOME)),
    )
    for grant in (
        "travel_grant",
        "adult_dependants_grant",
        "childcare_grant",
        "parents_learning_allowance",
    ):
        assert sim.calculate(f"{grant}_household_income", 2024)[1] == 45_000
