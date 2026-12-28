"""Family-level role selection for the joint Child Benefit charge."""

import pytest

from policyengine_uk.tests.test_structural_reform_periods import (
    HOUSEHOLD_HICBC,
    construct,
    couple,
    money,
    side_by_side,
)


def test_joint_charge_ranks_non_dependants_across_age_gap():
    families = {}
    for age, partner in ((46, 27), (47, 27), (50, 27), (34, 19), (35, 19)):
        for pay in ((30_000, 70_000), (45_000, 45_000)):
            family = couple(pay, child=True, years=(2026,))
            for name, years in (("person1", age), ("person2", partner)):
                person = family["people"][name]
                person["age"] = {2026: years}
                person["date_of_birth"] = {2026: (2026 - years) * 10_000 + 1006}
            families[f"gap{age}_{pay[0]}"] = family
    sim = construct(side_by_side(**families), {HOUSEHOLD_HICBC: {"2026": True}})
    # Both incomes together exceed £80,000. Floor £27.05 x 52.
    assert money(sim, "CB_HITC", 2026) == pytest.approx(
        [0, 1406, 0, 1406, 0, 0] * 5, abs=0.01
    )


@pytest.mark.parametrize("filled", [False, True])
def test_joint_charge_preserves_unmarked_family_after_false_fill(filled):
    families = side_by_side(
        marked=couple((45_000, 45_000), child=True),
        blank=couple((45_000, 45_000), child=True),
        excluded=couple((45_000, 45_000), child=True),
        parent=couple((45_000, 45_000), child=True),
    )
    for name, person in families["people"].items():
        if name.startswith("parent"):
            if name == "parent_person1":
                person["age"] = {2025: 65}
                person["date_of_birth"] = {2025: 19601006}
                person["is_parent"] = {2025: True}
            if not filled:
                continue
        if name.startswith("blank") and not filled:
            continue
        # Reloading fills missing flags with False.
        person["is_claimant_or_partner"] = {
            2025: name in ("marked_person1", "marked_person2", "excluded_person1")
        }
    sim = construct(families, {HOUSEHOLD_HICBC: {"2025": True}})
    # Floor £26.05 x 52. A sole marked claimant is below the threshold.
    totals = money(sim, "CB_HITC", 2025).reshape(4, 3).sum(axis=1)
    assert totals == pytest.approx([1354, 1354, 0, 1354], abs=0.01)


HEAD = {"is_benunit_head": True}
PARENT = {"is_parent": True}
PARTNER = {"is_claimant_or_partner": True}
NOT_PARTNER = {"is_claimant_or_partner": False}
CHILD = {"is_hbai_dependent_child": True}
NOT_CHILD = {"is_hbai_dependent_child": False}


def home(*members):
    """A family with a child of four and £1,406.60 of Child Benefit. Each other
    member is their pay, their age and what is entered about them."""
    people = {"child": {"age": {2026: 4}}}
    for i, (pay, age, *entries) in enumerate(members):
        person = {"age": age, "employment_income": pay}
        for entry in entries:
            person |= entry
        people[f"member{i}"] = {name: {2026: x} for name, x in person.items()}
    names = list(people)
    return {
        "people": people,
        "benunits": {"benunit": {"members": names, "child_benefit": {2026: 1_406.60}}},
        "households": {"household": {"members": names}},
    }


def charge_between_ordinary_homes(*members):
    """What each member pays, with an ordinary home on each side: £50,000
    between two is under £60,000, and £90,000 is over £80,000."""
    families = side_by_side(
        below=home((26_000, 40), (24_000, 40)),
        case=home(*members),
        above=home((46_000, 40), (44_000, 40)),
    )
    charge = money(
        construct(families, {HOUSEHOLD_HICBC: {"2026": True}}), "CB_HITC", 2026
    )
    assert charge[:3].tolist() == [0, 0, 0]
    assert charge[-3:].tolist() == [0, 1_406, 0]
    assert charge[3] == 0
    return charge[4:-3].tolist()


@pytest.mark.parametrize(
    "members, charge",
    [
        pytest.param(
            [(30_000, 65, HEAD), (70_000, 35)],
            [0, 1_406],
            id="head entered, partner 30 years younger",
        ),
        pytest.param(
            [(30_000, 57, HEAD), (85_000, 52), (0, 81)],
            [0, 1_406, 0],
            id="head entered, three generations",
        ),
        pytest.param(
            [(45_000, 49, PARENT), (70_000, 23)], [0, 1_406], id="one parent entered"
        ),
        # £70,000 alone would be charged half.
        pytest.param([(70_000, 20), (20_000, 17)], [1_406, 0], id="partner of 17"),
        # A parent's flag makes a partner of 19 in education a dependent child.
        pytest.param(
            [
                (70_000, 22, PARENT),
                (20_000, 19, {"is_in_non_advanced_education": True}),
            ],
            [1_406, 0],
            id="partner of 19 in education",
        ),
    ],
)
def test_joint_charge_counts_both_partners(members, charge):
    assert charge_between_ordinary_homes(*members) == charge


@pytest.mark.parametrize(
    "members, charge",
    [
        pytest.param([(55_000, 33), (10_000, 17)], [0, 0], id="16 years apart"),
        # £65,000 is charged a quarter: 25% of £1,406 is £351.50.
        pytest.param([(55_000, 32), (10_000, 17)], [351, 0], id="15 years apart"),
        pytest.param(
            [(55_000, 32, NOT_CHILD), (10_000, 17, CHILD)],
            [0, 0],
            id="15 years apart, entered as a child",
        ),
        pytest.param(
            [(30_000, 57), (25_000, 52), (28_000, 81)],
            [1_406, 0, 0],
            id="grandparent, nothing entered",
        ),
        pytest.param(
            [(30_000, 57, PARTNER), (25_000, 52, PARTNER), (28_000, 81, NOT_PARTNER)],
            [0, 0, 0],
            id="grandparent, claimant and partner entered",
        ),
    ],
)
def test_joint_charge_leaves_out_children_and_follows_entered_roles(members, charge):
    assert charge_between_ordinary_homes(*members) == charge
