"""A young person's own tax credit award when a reform removes that credit.

No one is responsible for a qualifying young person who receives Working Tax
Credit in their own right (SI 2002/2007 reg. 3(1) Rule 4, Case F). A reform that
neutralises Working Tax Credit ends that award, so the parent counts them again.
The household tests are in tax_credits_in_own_right.yaml.
"""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

YEAR = 2024
FAMILY = {
    "people": {
        "parent": {
            "age": {YEAR: 35},
            "is_parent": {YEAR: True},
            "child_tax_credit_reported": {YEAR: 5_000},
        },
        "young_person": {
            "age": {YEAR: 18},
            "current_education": {YEAR: "UPPER_SECONDARY"},
            "working_tax_credit_reported": {YEAR: 3_000},
        },
    },
    "benunits": {
        "benunit": {
            "members": ["parent", "young_person"],
            "would_claim_uc": {YEAR: False},
        }
    },
    "households": {"household": {"members": ["parent", "young_person"]}},
}


class no_working_tax_credit(Reform):
    def apply(self):
        self.neutralize_variable("working_tax_credit")


class no_child_tax_credit(Reform):
    def apply(self):
        self.neutralize_variable("child_tax_credit")


@pytest.mark.parametrize(
    "reform, counts",
    [(None, False), (no_working_tax_credit, True), (no_child_tax_credit, False)],
)
def test_award_ends_with_the_credit(reform, counts):
    simulation = Simulation(situation=FAMILY, reform=reform)
    young_person = simulation.calculate(
        "is_child_or_qualifying_young_person_for_child_tax_credit", YEAR
    )[1]
    assert young_person == counts
