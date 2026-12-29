"""Parental income entered through a form or for only one student."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_maintenance_loan_at_parents_home import (
    ARRANGEMENT,
    HOME,
    family,
    person,
)


def test_default_entries_do_not_show_a_dependent_student():
    sim = family(dict(adult={}, other={}, child={}))
    for name, variable in sim.tax_benefit_system.variables.items():
        if variable.is_input_variable():
            holder = sim.populations[variable.entity.key].get_holder(name)
            sim.set_input(name, 2024, holder.default_array())
    sim.set_input("maintenance_loan_sponsor_income", 2024, [0, 0, 0])
    assert sim.calculate("maintenance_loan", 2024) == pytest.approx([0, 0, 0], abs=0.01)


def test_nil_for_one_student_does_not_replace_anothers_missing_entry():
    people, units, homes = {}, {}, {}
    for i in range(2):
        members = [f"{role}{i}" for role in ("father", "mother", "other", "student")]
        people.update(
            zip(
                members,
                [
                    person(55),
                    person(47),
                    person(39, 45000),
                    person(19, in_HE=True, **{ARRANGEMENT: HOME}),
                ],
            )
        )
        units[str(i)] = {"members": members}
        homes[str(i)] = {"members": members, "region": {2024: "NORTH_WEST"}}
    people["student0"]["maintenance_loan_sponsor_income"] = {2024: 0}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    # The second family stays ambiguous. £8,610 less 2,894 complete £6.91
    # steps on £45,000 - £25,000 (reg 80A).
    assert sim.calculate("maintenance_loan", 2024)[[3, 7]] == pytest.approx(
        [8610, 5716], abs=0.01
    )


def test_zero_without_residence_evidence_keeps_the_ambiguous_family_income():
    sim = family(
        dict(
            grandfather=person(55),
            grandmother=person(47),
            mother=person(39, 45000),
            student=person(19, in_HE=True, maintenance_loan_sponsor_income=0),
        ),
        tenure="RENT_FROM_COUNCIL",
    )
    # The middle generation could be a parent. Keep the fallback away rate
    # of £10,227 less 2,923 complete £6.84 steps on £20,000.
    assert sim.calculate("maintenance_loan", 2024)[-1] == pytest.approx(7304, abs=0.01)


def test_one_students_entry_keeps_the_parents_income_of_another():
    """The parents' income is £50,000 - £1,130 for the other student = £48,870.
    The younger student enters that, the older one doesn't. Both have £8,610 less
    3,454 complete £6.91 steps on £23,870."""
    sim = family(
        dict(
            father=person(55, 30000),
            mother=person(47, 20000),
            brother=person(37, 20000),
            younger=person(
                19,
                in_HE=True,
                maintenance_loan_sponsor_income=48870,
                **{ARRANGEMENT: HOME},
            ),
            older=person(20, in_HE=True, **{ARRANGEMENT: HOME}),
        ),
        tenure="RENT_FROM_COUNCIL",
    )
    assert sim.calculate("maintenance_loan", 2024)[[3, 4]] == pytest.approx(
        [5156, 5156], abs=0.01
    )


def test_a_later_array_replaces_the_parents_income_of_every_student():
    """£8,610 less 560 complete £6.91 steps on £28,870 - £25,000."""
    student = dict(in_HE=True, **{ARRANGEMENT: HOME})
    sim = family(
        dict(
            father=person(55, 30000),
            mother=person(47, 20000),
            younger=person(19, maintenance_loan_sponsor_income=48870, **student),
            older=person(20, **student),
        ),
        tenure="RENT_FROM_COUNCIL",
    )
    sim.set_input("maintenance_loan_sponsor_income", 2024, [0, 0, 28870, 28870])
    assert sim.calculate("maintenance_loan", 2024)[[2, 3]] == pytest.approx(
        [8050, 8050], abs=0.01
    )


def test_an_entry_in_another_home_keeps_the_parents_income():
    people, units, homes = {}, {}, {}
    for i in range(2):
        members = [f"{role}{i}" for role in ("father", "mother", "student")]
        student = person(19, in_HE=True, **{ARRANGEMENT: HOME})
        people.update(zip(members, [person(55, 30000), person(47, 20000), student]))
        units[str(i)] = {"members": members}
        homes[str(i)] = {"members": members, "region": {2024: "NORTH_WEST"}}
    people["student0"]["maintenance_loan_sponsor_income"] = {2024: 0}
    sim = Simulation(situation=dict(people=people, benunits=units, households=homes))
    # The first student's entry is nothing. The second has £8,610 less 3,617
    # complete £6.91 steps on £25,000.
    assert sim.calculate("maintenance_loan", 2024)[[2, 5]] == pytest.approx(
        [8610, 4993], abs=0.01
    )
