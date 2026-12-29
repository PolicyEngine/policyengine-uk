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


DLA = {"dla_sc_category": "LOWER", "is_disabled_for_benefits": True}
FOSTER_BABY = "uc_is_responsible_foster_parent_of_child_under_one"


@pytest.mark.parametrize(
    "fact, answer, place",
    [
        (DLA, None, 3_382),
        (DLA, "NO", 3_382),
        ({"has_education_health_and_care_plan": True}, None, 3_382),
        ({"has_education_health_and_care_plan": True}, "NO", 3_382),
        ({"is_looked_after_by_local_authority": True}, None, 3_382),
        ({"is_looked_after_by_local_authority": True}, "YES", 3_382),
        # Looked after by an authority in Scotland or Northern Ireland only.
        ({"is_looked_after_by_local_authority": True}, "NO", 0),
        ({}, "NO", 0),
    ],
)
def test_a_childs_own_route_needs_no_income_test(fact, answer, place):
    """SI 2014/2147 reg. 1(2): these routes need no income test. NO rules out
    care outside England and Wales."""
    people = family({}, {}, child_age=2, employment_income=80_000)
    people["child"].update(fact)
    if answer:
        people["child"][STATUS] = answer
    for region, amount in [("NORTH_WEST", place), ("WALES", 0)]:
        for result in in_every_order(people, [TARGETED], region=region):
            assert result[TARGETED]["child"] == pytest.approx(amount, abs=0.01)


def test_disabled_child_keeps_the_place_beside_a_foster_baby():
    """Universal Credit: 11,650.92 + 12 x 164.79 - 55% x (20,386.03 - 8,520)
    = 7,102.09. The place no longer follows it: two terms are 3,382. The disabled
    child amount brings the Cold Weather Payment, 25 x 0.52 periods in the North
    West = 13."""
    trader = {"self_employment_income": 6_000}
    people = family({**trader, FOSTER_BABY: True}, trader, child_age=2)
    people["child"].update(DLA)
    for result in in_every_order(people, [AWARD, TARGETED, NET]):
        assert result[AWARD] == pytest.approx(7_102.09, abs=0.01)
        assert result[TARGETED]["child"] == pytest.approx(3_382, abs=0.01)
        assert result[NET] == pytest.approx(25_386.29 + 13, abs=0.01)


def test_disabled_child_beside_an_older_adopted_child():
    trader = {"self_employment_income": 6_000}
    people = family({**trader, ADOPTER: True}, trader, child_age=2)
    people["placed"] = {**people["child"], "age": 6, "is_placed_for_adoption": True}
    people["child"].update(DLA)
    for result in in_every_order(people, [AWARD, TARGETED]):
        assert result[AWARD] == pytest.approx(10_749.37, abs=0.01)
        assert result[TARGETED]["child"] == pytest.approx(3_382, abs=0.01)


@pytest.mark.parametrize("answer, amount", [(None, 3_382), ("YES", 3_382), ("NO", 0)])
def test_placement_of_more_than_a_year_ago(answer, amount):
    """No first-year adopter: the child is looked after until the order. NO is for
    a child whom another agency placed."""
    trader = {"self_employment_income": 6_000}
    people = family({**trader, FOSTER_BABY: True}, trader, child_age=2)
    people["child"]["is_placed_for_adoption"] = True
    if answer:
        people["child"][STATUS] = answer
    for result in in_every_order(people, [AWARD, TARGETED]):
        assert result[AWARD] == pytest.approx(5_124.60, abs=0.01)
        assert result[TARGETED]["child"] == pytest.approx(amount, abs=0.01)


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
