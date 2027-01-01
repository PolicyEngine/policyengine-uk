"""Annual claim evidence under SI 2014/1230 regulation 8."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def household(ages, year=2024, *, paid=False, edit=False, earlier_age=None):
    people, units, homes = {}, {}, {}
    for key in ("a", "b") if edit else ("a",):
        members = []
        for i, age in enumerate(ages if key == "a" else [35]):
            name = f"{key}{i}"
            members.append(name)
            people[name] = {"age": {year: age}}
        worker = people[members[0]]
        if earlier_age is not None:
            worker["age"][2021] = earlier_age
        worker["weekly_hours"] = {year: 31}
        worker["self_employment_income"] = {year: 4800}
        worker["working_tax_credit_reported"] = (
            {year: 2604.25} if paid else {year if edit else 2021: 1800}
        )
        unit = units[key] = {"members": members, "would_claim_pc": {year: False}}
        if len(members) > 2:
            worker["child_tax_credit_reported"] = {2021: 2400}
        if edit or len(members) > 2:
            unit["uc_reported_capital"] = {year: 18500}
        if edit:
            if key == "b":
                unit["would_claim_uc"] = {year: False}
        elif paid:
            worker["universal_credit_reported"] = {year: 520.35}
        elif len(members) > 2:
            people[members[ages.index(34)]]["universal_credit_reported"] = {2021: 2000}
        else:
            unit["would_claim_uc"] = {2021: True}
        homes[key] = {
            "members": members,
            "region": {year: "NORTH_EAST"},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )


@pytest.mark.parametrize(
    "year,ages,amount",
    [(2023, [70], 3231.7800), (2024, [70], 3456.5500), (2024, [72, 70], 5956.8000)],
)
def test_prior_pension_age(year, ages, amount):
    # SI 2002/2005 Sch 2. 366 * 8.83 or 365 * (9.47 + 6.85 for a couple).
    sim = household(ages, year)
    assert sim.calculate("working_tax_credit", year)[0] == pytest.approx(
        amount, abs=0.001
    )


def test_pension_age_payment():
    # Annual saving, 365 * 9.47. No migration date is supplied.
    sim = household([70], paid=True)
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        3456.5500, abs=0.001
    )
    assert sim.calculate("universal_credit", 2024)[0] == 0


@pytest.mark.parametrize("ages", [[35], [35, 34, 10, 8]])
@pytest.mark.parametrize("copy_at", ["never", "before", "after"])
def test_replace_partial_choice(ages, copy_at):
    original = household(ages, edit=True)
    sim = original.clone() if copy_at == "before" else original
    sim.set_input("would_claim_uc", 2024, [True, False])
    if copy_at == "after":
        sim = sim.clone()
    assert sim.calculate("working_tax_credit", 2024) == pytest.approx(
        [0, 3456.5500], abs=0.001
    )
    assert sim.calculate("child_tax_credit", 2024).tolist() == [0, 0]
    if copy_at == "before":
        assert not original.calculate("claims_universal_credit", 2024)[0]


@pytest.mark.parametrize("ages", [[35, 10, 34], [35, 34, 10]])
def test_prior_partner_payment(ages):
    sim = household(ages)
    assert sim.calculate("working_tax_credit", 2024)[0] == 0
    assert sim.calculate("child_tax_credit", 2024)[0] == 0


def test_closest_age_is_person_specific():
    sim = household([72, 70])
    # A nearer observation puts one partner below 66 in the claim year.
    sim.set_input("age", 2022, [70, 66])
    assert sim.calculate("working_tax_credit", 2024)[0] == 0


def test_age_entered_for_one_partner_only():
    sim = household([72, 70], earlier_age=69)
    # The claim year's own evidence takes precedence over later ages.
    sim.set_input("age", 2022, [66, 68])
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        5956.8000, abs=0.001
    )


def test_explicit_partner_across_age_gap():
    sim = household([55, 10, 34])
    sim.set_input("is_couple", 2024, [True])
    assert sim.calculate("tax_credits", 2024)[0] == 0


def test_claim_year_birth_date_and_cached_roles():
    sim = household([70])
    sim.set_input("date_of_birth", 2021, [19540406])
    # The birth date places this worker above 66 even without an age entry.
    assert sim.calculate("working_tax_credit", 2024)[0] == pytest.approx(
        3456.5500, abs=0.001
    )


def test_history_does_not_replace_other_years_inputs():
    sim = household([35, 10, 34])
    roles = sim.calculate("is_claimant_or_partner", 2021).copy()
    assert sim.calculate("tax_credits", 2024)[0] == 0
    assert sim.calculate("is_claimant_or_partner", 2021).tolist() == roles.tolist()


@pytest.mark.parametrize("year,amount", [(2023, 3231.7800), (2024, 3456.5500)])
@pytest.mark.parametrize("region", ["NORTH_EAST", "NORTHERN_IRELAND"])
def test_students_claim_before_2022_left_the_award(year, amount, region):
    course = {
        "current_education": {2021: "TERTIARY"},
        "is_in_full_time_education": {2021: True},
    }
    refused = {"meets_uc_education_condition": {2021: False}}
    paid = {"universal_credit_reported": {2021: 500}}
    worker = {
        "age": {year: 35},
        "weekly_hours": {year: 31},
        "self_employment_income": {year: 4800},
        "working_tax_credit_reported": {2021: 1800},
    }
    other = {"age": {year: 35}}
    # Who is in the family, and whether the claim of 2021 left the award.
    cases = [
        ([dict(worker, **course)], True),
        ([dict(worker, **refused)], True),
        ([worker], False),
        ([dict(worker, **course, **paid)], False),
        ([dict(worker, **course), other], False),
        ([dict(worker, **course), dict(other, **course)], True),
    ]
    people, units, homes = {}, {}, {}
    for i, (adults, _) in enumerate(cases):
        names = [f"p{i}_{j}" for j in range(len(adults))]
        people.update(zip(names, adults))
        units[f"b{i}"] = {
            "members": names,
            "is_married": {2021: len(names) == 2},
            "would_claim_uc": {2021: True, year: False},
        }
        homes[f"h{i}"] = {
            "members": names,
            "region": {2021: region},
            "tenure_type": {2021: "OWNED_OUTRIGHT"},
        }
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    # WRA 2012 s 4(1)(d), SI 2014/1230 reg 8 before SI 2022/752. Basic and
    # 30-hour elements, and the second adult's in the last home.
    couple = {2023: 5574.1800, 2024: 5956.8000}[year]
    expected = [
        (couple if len(adults) == 2 else amount) * kept for adults, kept in cases
    ]
    assert sim.calculate("working_tax_credit", year) == pytest.approx(
        expected, abs=0.001
    )


def test_students_claim_from_2022_ends_the_award():
    sim = household([35])
    sim.set_input("would_claim_uc", 2021, [False])
    sim.set_input("would_claim_uc", 2022, [True])
    sim.set_input("would_claim_uc", 2024, [False])
    sim.set_input("meets_uc_education_condition", 2022, [False])
    # SI 2014/1230 reg 8(2B), from 25 July 2022.
    assert sim.calculate("working_tax_credit", 2024)[0] == 0


def test_child_born_after_claim():
    sim = household([35, 2, 34])
    sim.set_input("date_of_birth", 2024, [0, 20220406, 0])
    assert sim.calculate("tax_credits", 2024)[0] == 0
