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


def wide_age_gap(entry, reversed_order, child=True):
    """People of 50 and 29, the younger with the reports, and a child of 5."""
    people = {
        "elder": {"age": {YEAR: 50}, "weekly_hours": {YEAR: 30}},
        "younger": {
            "age": {YEAR: 29},
            "child_tax_credit_reported": {YEAR: 3_000},
            "working_tax_credit_reported": {YEAR: 3_000},
        },
    }
    if child:
        people["child"] = {"age": {YEAR: 5}}
    names = list(people)[::-1] if reversed_order else list(people)
    return {
        "people": {name: people[name] for name in names},
        "benunits": {
            "benunit": {
                "members": names,
                "would_claim_uc": {YEAR: False},
                **{name: {YEAR: value} for name, value in entry.items()},
            }
        },
        "households": {"household": {"members": names}},
    }


@pytest.mark.parametrize("reversed_order", [False, True])
@pytest.mark.parametrize(
    "entry", [{"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}]
)
def test_an_entered_couple_shares_a_claim_whatever_the_age_gap(entry, reversed_order):
    simulation = Simulation(situation=wide_age_gap(entry, reversed_order))
    for variable in ("would_claim_CTC", "would_claim_WTC", "is_CTC_eligible"):
        assert simulation.calculate(variable, YEAR).all(), variable
    assert not simulation.calculate("receives_tax_credits_in_own_right", YEAR).any()
    assert simulation.calculate("child_tax_credit", YEAR)[0] > 0
    assert simulation.calculate("working_tax_credit", YEAR)[0] > 0


@pytest.mark.parametrize("reversed_order", [False, True])
def test_without_that_entry_the_younger_adult_is_presumed_a_child(reversed_order):
    simulation = Simulation(situation=wide_age_gap({}, reversed_order))
    assert simulation.calculate("receives_tax_credits_in_own_right", YEAR).sum() == 1
    assert not simulation.calculate("would_claim_CTC", YEAR).any()
    assert not simulation.calculate("would_claim_WTC", YEAR).any()


@pytest.mark.parametrize("reversed_order", [False, True])
@pytest.mark.parametrize(
    "entry", [{"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}]
)
@pytest.mark.parametrize("elder, partner", [(19, 16), (19, 17), (40, 17)])
def test_an_entered_partner_can_be_sixteen(elder, partner, entry, reversed_order):
    """Both members of a couple that claims are at least 16 (TCA 2002 s.3(3))."""
    people = {
        "elder": {"age": {YEAR: elder}},
        "partner": {
            "age": {YEAR: partner},
            "current_education": {YEAR: "NOT_IN_EDUCATION"},
            "child_tax_credit_reported": {YEAR: 3_000},
        },
        "child": {"age": {YEAR: 1}},
    }
    names = list(people)[::-1] if reversed_order else list(people)
    simulation = Simulation(
        situation={
            "people": {name: people[name] for name in names},
            "benunits": {
                "benunit": {
                    "members": names,
                    "would_claim_uc": {YEAR: False},
                    **{name: {YEAR: value} for name, value in entry.items()},
                }
            },
            "households": {"household": {"members": names}},
        }
    )
    assert simulation.calculate("would_claim_CTC", YEAR).all()
    assert not simulation.calculate("receives_tax_credits_in_own_right", YEAR).any()
    # One child of 1. A £15 margin holds with and without daily rounding.
    if partner == 17:
        assert simulation.calculate("child_tax_credit", YEAR)[0] == pytest.approx(
            3_455, abs=15
        )
