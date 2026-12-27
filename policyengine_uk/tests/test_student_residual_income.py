"""Education (Student Support) Regulations 2011, Schedule 4 and regs 44, 47."""

import pytest

from policyengine_uk.tests.test_maintenance_loan_at_parents_home import (
    ARRANGEMENT,
    HOME,
    INCOME,
    both_parents,
    family,
    person,
)
from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "interest, residual", [(3600, 0), (2000, 0), (3599.99, 0), (3600.01, 0.01)]
)
@pytest.mark.parametrize("route", ["rented", "same", "owner", "away"])
def test_student_relief_stops_at_zero(interest, residual, route):
    student = person(
        20,
        in_HE=True,
        personal_pension_contributions=3600,
        savings_interest_income=interest,
    )
    parents = dict(parent=person(60 if route == "rented" else 48, 25000))
    if route == "same":
        sim = family(dict(**parents, partner=person(46), student=student))
    else:
        student[ARRANGEMENT] = {
            2024: "AWAY_OUTSIDE_LONDON" if route == "away" else HOME
        }
        sim = family(
            parents,
            dict(student=student),
            tenure="OWNED_OUTRIGHT" if route == "owner" else "RENT_PRIVATELY",
        )
    # Entered as away, the old total leaves the parents out. It stays as it was:
    # taking the pension off would move it further from the law's £25,000.
    expected = interest if route == "away" else 25000 + residual
    assert sim.calculate(INCOME, 2024)[-1] == pytest.approx(expected, abs=0.01)
    assert sim.calculate("maintenance_loan", 2024)[-1] == pytest.approx(
        10227 if route == "away" else 8610, abs=0.01
    )


@pytest.mark.parametrize("loss", [0, 3000])
@pytest.mark.parametrize("place", [HOME, "AWAY_OUTSIDE_LONDON"])
def test_student_relief_with_old_sponsor_uses_income_before_loss(loss, place):
    # Paragraph 1(o) uses Step 1. The student's £1,000 is fully relieved.
    sim = family(
        dict(parent=person(48, 45000, trading_loss=loss)),
        dict(
            student=person(
                20,
                in_HE=True,
                savings_interest_income=1000,
                personal_pension_contributions=1000,
                maintenance_loan_living_arrangement=place,
                travel_grant_abroad_placement=True,
                travel_grant_eligible_expenses=3000,
            )
        ),
        tenure="OWNED_OUTRIGHT",
    )
    assert sim.calculate(INCOME, 2024)[1] == pytest.approx(45000, abs=0.01)
    assert sim.calculate("travel_grant", 2024)[1] == pytest.approx(
        2697 - 5204 / 8.73, abs=0.01
    )


def test_net_pay_already_in_adjusted_income():
    sim = family(
        dict(
            student=person(
                26,
                30000,
                in_HE=True,
                employee_pension_contributions=2000,
                adjusted_net_income=28000,
            )
        )
    )
    assert sim.calculate(INCOME, 2024)[0] == pytest.approx(28000, abs=0.01)


@pytest.mark.parametrize("answer,loan", [(True, 8610), (False, 4993), (None, 4993)])
def test_three_years_before_course(answer, loan):
    inputs = {} if answer is None else {"maintenance_loan_self_supported": answer}
    sim = family(
        dict(parent=person(60, 50000)),
        dict(
            student=person(
                23, in_HE=True, maintenance_loan_living_arrangement=HOME, **inputs
            )
        ),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[1] == pytest.approx(loan, abs=0.01)


@pytest.mark.parametrize("parent,loan", [(True, 10158), (None, 6573)])
def test_baby_in_grandparents_unit(parent, loan):
    # Without an entry the baby can be a sibling, so the previous result stays.
    members = both_parents()
    members["student"] = person(
        20, in_HE=True, **({"is_parent": True} if parent else {})
    )
    sim = family(dict(**members, baby=person(1)), tenure="RENT_PRIVATELY")
    assert sim.calculate("maintenance_loan", 2024)[2] == pytest.approx(loan, abs=0.01)


@pytest.mark.parametrize("entered", [True, False])
def test_twenty_year_old_sibling_without_income(entered):
    # Schedule 4 para 3(3) has no age limit: 26,000 - 1,130 is under 25,000.
    inputs = {INCOME: 26000 - 1130} if entered else {}
    sim = family(
        dict(
            parent=person(45, 26000),
            sibling=person(20, is_in_non_advanced_education=True),
        ),
        dict(
            student=person(
                20, in_HE=True, maintenance_loan_living_arrangement=HOME, **inputs
            )
        ),
        tenure="RENT_PRIVATELY",
    )
    assert sim.calculate("maintenance_loan", 2024)[2] == pytest.approx(8610, abs=0.01)


@pytest.mark.parametrize("other,grant", [(0, 3545), (3796, 3545), (3796.01, 0)])
def test_parent_income_is_not_dependant_income(other, grant):
    sim = Simulation(
        situation={
            "people": {
                "parent": {"age": {2025: 60}, "employment_income": {2025: 20000}},
                "student": {
                    "age": {2025: 20},
                    "in_HE": {2025: True},
                    ARRANGEMENT: {2025: HOME},
                    "adult_dependants_grant_has_other_adult_dependant": {2025: True},
                    "adult_dependants_grant_other_adult_income": {2025: other},
                },
            },
            "benunits": {name: {"members": [name]} for name in ("parent", "student")},
            "households": {
                "home": {
                    "members": ["parent", "student"],
                    "region": {2025: "NORTH_WEST"},
                    "tenure_type": {2025: "RENT_PRIVATELY"},
                }
            },
        }
    )
    assert sim.calculate("adult_dependants_grant", 2025)[1] == pytest.approx(
        grant, abs=0.01
    )
