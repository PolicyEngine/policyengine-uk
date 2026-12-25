"""A student's grants do not depend on what another family enters.

An unmarried partner of a student under 25 does not count (Education (Student
Support) Regulations 2011 reg. 42(1)(h)). The model takes a couple as married
unless is_married says otherwise.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

STUDENT = {
    "age": 24,
    "current_education": "TERTIARY",
    "is_parent": True,
}
PARTNER = {"age": 24, "employment_income": 17_000, "is_parent": True}


def learning_allowances(families):
    """Parents' Learning Allowance of each family's student. A family is what it
    enters for is_married (None for nothing) and its child's inputs."""
    people, benunits, households = {}, {}, {}
    for i, (married, child) in enumerate(families):
        members = {
            f"student_{i}": STUDENT,
            f"partner_{i}": PARTNER,
            f"child_{i}": child,
        }
        for name, inputs in members.items():
            people[name] = {key: {2026: value} for key, value in inputs.items()}
        benunits[f"family_{i}"] = {"members": list(members)}
        if married is not None:
            benunits[f"family_{i}"]["is_married"] = {2026: married}
        households[f"home_{i}"] = {
            "members": list(members),
            "region": {2026: "LONDON"},
        }
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return np.asarray(simulation.calculate("parents_learning_allowance", 2026))[::3]


def test_a_family_that_leaves_marriage_out_beside_one_that_enters_it():
    young = {"age": 3}
    # £2,024 - (£17,000 - £14,910) / 2 = £979 where the partner counts.
    assert learning_allowances([(None, young)]) == pytest.approx([979])
    assert learning_allowances(
        [(None, young), (False, young), (True, young)]
    ) == pytest.approx([979, 2_024, 979])


def test_an_amount_entered_for_another_familys_child():
    # £17,000 of the partner's pay counts for nothing where they are not
    # married, so the child's £16,000 decides. £16,000 less 28% of £3,430 is
    # £15,039.60: £2,024 - £129.60 / 2 = £1,959.20. Sick pay and the tax it adds
    # don't count.
    child = {
        "age": 17,
        "current_education": "UPPER_SECONDARY",
        "employment_income": 16_000,
        "statutory_sick_pay": 1_000,
    }
    entered = {**child, "taxable_employment_income": 17_000, "income_tax": 886}
    expected = pytest.approx([1_959.20] * 2, abs=0.01)
    assert learning_allowances([(False, child), (False, child)]) == expected
    assert learning_allowances([(False, child), (False, entered)]) == expected
