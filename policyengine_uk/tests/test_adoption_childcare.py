"""SI 2014/2147 reg. 1(2) provides an independent route for a child leaving care."""

import pytest

from policyengine_uk.tests.test_uc_responsible_carer_order import (
    ADOPTER,
    AWARD,
    family,
    in_every_order,
)

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

TARGETED = "targeted_childcare_entitlement"
NET = "household_net_income"
STATUS = "child_left_care_status"


@pytest.mark.parametrize("answer", [None, "YES"])
def test_adopters_child_keeps_targeted_hours_above_the_income_limit(answer):
    trader = {"self_employment_income": 6_000}
    people = family({**trader, ADOPTER: True}, trader, child_age=2)
    if answer:
        people["child"][STATUS] = answer
    for result in in_every_order(people, [AWARD, TARGETED, NET]):
        assert result[AWARD] == pytest.approx(5_124.60, abs=0.01)
        # Two terms of 15 hours at £8.90 over a 38-week year.
        assert result[TARGETED]["child"] == pytest.approx(3_382, abs=0.01)
        assert result[NET] == pytest.approx(21_833.21, abs=0.01)


@pytest.mark.parametrize(
    "age, answer, adopter, region, amount",
    [
        (1, None, True, "NORTH_WEST", 0),
        (2, "NO", True, "NORTH_WEST", 0),
        (2, None, False, "NORTH_WEST", 0),
        (2, "YES", False, "NORTH_WEST", 3_382),
        # The April birthday leaves one targeted term before universal hours.
        (3, None, True, "NORTH_WEST", 1_691),
        (4, None, True, "NORTH_WEST", 0),
        (2, "YES", True, "WALES", 0),
        (2, "YES", True, "SCOTLAND", 0),
        (2, "YES", True, "NORTHERN_IRELAND", 0),
    ],
)
def test_childcare_by_age_status_and_nation(age, answer, adopter, region, amount):
    people = family({ADOPTER: adopter}, {}, child_age=age, employment_income=80_000)
    if answer:
        people["child"][STATUS] = answer
    for result in in_every_order(people, [TARGETED], region=region):
        assert result[TARGETED]["child"] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("answer, amount", [(None, 3_382), ("YES", 3_382), ("NO", 0)])
def test_child_placed_for_adoption_before_the_order(answer, amount):
    """Still looked after (Adoption and Children Act 2002 s. 18(3)): YES."""
    trader = {"self_employment_income": 6_000}
    people = family({**trader, ADOPTER: True}, trader, child_age=2)
    people["child"]["is_placed_for_adoption"] = True
    if answer:
        people["child"][STATUS] = answer
    for result in in_every_order(people, [TARGETED]):
        assert result[TARGETED]["child"] == pytest.approx(amount, abs=0.01)


def test_the_assumption_is_for_the_child_marked_as_placed():
    people = family({ADOPTER: True, "employment_income": 45_000}, {}, child_age=2)
    people["placed"] = {**people["child"], "age": 6, "is_placed_for_adoption": True}
    for result in in_every_order(people, [TARGETED]):
        assert result[TARGETED]["child"] == pytest.approx(0, abs=0.01)
    people["placed"]["age"] = 3
    for result in in_every_order(people, [TARGETED]):
        assert result[TARGETED]["child"] == pytest.approx(0, abs=0.01)
        assert result[TARGETED]["placed"] == pytest.approx(1_691, abs=0.01)


def test_no_keeps_the_income_route():
    people = family({}, {}, child_age=2, employment_income=6_000)
    people["child"][STATUS] = "NO"
    for result in in_every_order(people, [TARGETED]):
        assert result[TARGETED]["child"] == pytest.approx(3_382, abs=0.01)


def test_one_child_leaving_care_does_not_qualify_a_sibling():
    people = family({}, {}, child_age=2, employment_income=80_000)
    people["sibling"] = {**people["child"], STATUS: "YES"}
    for result in in_every_order(people, [TARGETED]):
        assert result[TARGETED]["child"] == pytest.approx(0, abs=0.01)
        assert result[TARGETED]["sibling"] == pytest.approx(3_382, abs=0.01)
