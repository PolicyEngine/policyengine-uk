"""Child Benefit after leaving education applies to the year entered (#3286).

It ends with the terminal date, the first of four dates in the year after the
person left or sat their last exam, or 20 weeks after they left (SI 2006/223
regulations 7 and 5).

By hand, for an only child: £26.05 x 52 = £1,354.60 in 2025-26 and
£27.05 x 52 = £1,406.60 in 2026-27.
"""

import pytest

from policyengine_uk import Simulation

NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
YEARS = (2025, 2026, 2027, 2028)
TERMINAL_DATE = "is_before_child_benefit_terminal_date"
EXTENSION = "is_in_child_benefit_extension_period"


def leavers(fact, entered, age, reform=None):
    """In each nation, a couple and a young person who has left education."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for nation in NATIONS:
        members = [f"{nation} {who}" for who in ("mother", "father", "leaver")]
        situation["people"] |= {
            members[0]: {"age": {2025: 45}},
            members[1]: {"age": {2025: 45}},
            members[2]: {
                "age": {2025: age},
                "current_education": {2025: "NOT_IN_EDUCATION"},
                fact: entered,
            },
        }
        situation["benunits"][nation] = {
            "members": members,
            "would_claim_child_benefit": {2025: True},
        }
        situation["households"][nation] = {"members": members, "region": {2025: nation}}
    return Simulation(situation=situation, reform=reform)


def paid(simulation, years=YEARS):
    amounts = {}
    for year in years:
        by_family = simulation.calculate("child_benefit", year)
        amounts[year] = [round(float(v), 2) for v in by_family]
    return amounts


@pytest.mark.parametrize(
    "fact, age", [(TERMINAL_DATE, 18), (TERMINAL_DATE, 19), (EXTENSION, 17)]
)
def test_child_benefit_ends_after_the_year_entered(fact, age):
    simulation = leavers(fact, {2025: True}, age)
    assert paid(simulation) == {
        2025: [1_354.60] * 4,
        2026: [0] * 4,
        2027: [0] * 4,
        2028: [0] * 4,
    }


def test_leaving_in_the_second_year_pays_in_the_second_year():
    simulation = leavers(TERMINAL_DATE, {2026: True}, 18)
    assert paid(simulation, (2025, 2026, 2027)) == {
        2025: [0] * 4,
        2026: [1_406.60] * 4,
        2027: [0] * 4,
    }


@pytest.mark.parametrize("fact, age", [(TERMINAL_DATE, 20), (EXTENSION, 18)])
def test_the_age_limits_still_apply_in_the_year_entered(fact, age):
    simulation = leavers(fact, {2025: True}, age)
    assert paid(simulation, (2025, 2026)) == {2025: [0] * 4, 2026: [0] * 4}


def test_a_reform_and_its_baseline_pay_once():
    reform = {"gov.hmrc.child_benefit.amount.eldest": {"2025": 30}}
    simulation = leavers(TERMINAL_DATE, {2025: True}, 18, reform)
    # £30 x 52.
    assert paid(simulation, (2025, 2026)) == {2025: [1_560] * 4, 2026: [0] * 4}
    assert paid(simulation.baseline, (2025, 2026)) == {
        2025: [1_354.60] * 4,
        2026: [0] * 4,
    }
