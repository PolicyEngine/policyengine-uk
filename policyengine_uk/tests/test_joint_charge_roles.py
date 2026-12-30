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
SCHOOL = {"is_in_non_advanced_education": True}
BEGUN_AT_18 = {"age_started_or_accepted_current_education_or_training": 18}
NO_SCHOOL = {"current_education": "NOT_IN_EDUCATION"}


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
        pytest.param(
            [(70_000, 20), (20_000, 17, NO_SCHOOL)], [1_406, 0], id="partner of 17"
        ),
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
        pytest.param(
            [(55_000, 33), (10_000, 17, NO_SCHOOL)], [0, 0], id="16 years apart"
        ),
        # £65,000 is charged a quarter: 25% of £1,406 is £351.50.
        pytest.param(
            [(55_000, 32), (10_000, 17, NO_SCHOOL)], [351, 0], id="15 years apart"
        ),
        pytest.param(
            [(55_000, 32, NOT_CHILD), (10_000, 17, CHILD, NO_SCHOOL)],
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


def awarded_family(*members):
    """A family whose Child Benefit the model works out. Each member is their
    income, their age and what is entered about them. Income is interest, which
    counts in full in adjusted net income (ITA 2007 s. 58)."""
    people = {}
    for i, (income, age, *entries) in enumerate(members):
        person = {"age": age, "savings_interest_income": income}
        for entry in entries:
            person |= entry
        people[f"member{i}"] = {name: {2026: x} for name, x in person.items()}
    names = list(people)
    return {
        "people": people,
        "benunits": {"benunit": {"members": names}},
        "households": {"household": {"members": names}},
    }


def benefit_and_charges(*members, years=(2026,), beside=None):
    """The family's Child Benefit and what each member is charged."""
    families = {"case": awarded_family(*members)}
    if beside is not None:
        families["beside"] = awarded_family(*beside)
    changes = {HOUSEHOLD_HICBC: {str(year): True for year in years}}
    sim = construct(side_by_side(**families), changes)
    charge = money(sim, "CB_HITC", 2026)[: len(members)]
    return money(sim, "child_benefit", 2026)[0], charge.tolist()


# Child Benefit for one child is £27.05 x 52 = £1,406.60, and the charge a
# hundredth of £1,406 for each £200 over £60,000 (ITEPA 2003 s. 681C), on the
# claimant or partner with the higher income (s. 681B).
ONE_CHILD = pytest.approx(1_406.60, abs=0.01)


@pytest.mark.parametrize(
    "members, charge",
    [
        pytest.param([(55_000, 45), (10_000, 18, SCHOOL)], [0, 0], id="pupil of 18"),
        pytest.param(
            [(55_000, 32, PARENT), (10_000, 17, SCHOOL)],
            [0, 0],
            id="pupil 15 years younger",
        ),
        pytest.param(
            [(30_000, 45), (90_000, 18, SCHOOL)],
            [0, 0],
            id="pupil with more than the parent",
        ),
        pytest.param(
            [(60_000, 45), (200, 18, SCHOOL)], [0, 0], id="parent at the limit"
        ),
        # The parent's own £200 over: 1% of £1,406 is £14.06.
        pytest.param(
            [(60_200, 45), (90_000, 18, SCHOOL)], [14, 0], id="parent £200 over"
        ),
        # A course begun before 19 still counts at 19 (SI 2006/223 reg. 3).
        pytest.param(
            [(55_000, 45), (10_000, 19, SCHOOL, BEGUN_AT_18)],
            [0, 0],
            id="pupil of 19",
        ),
        # £35,000 twice is half the band: 50% of £1,406.
        pytest.param(
            [(35_000, 45), (35_000, 44), (30_000, 18, SCHOOL)],
            [703, 0, 0],
            id="two parents and a pupil",
        ),
        # The grandparent counts, the pupil doesn't: £65,000 is 25%, £351.50.
        pytest.param(
            [(20_000, 75), (45_000, 45), (30_000, 18, SCHOOL)],
            [0, 351, 0],
            id="three generations",
        ),
        # The model assumes a 17-year-old is in education, so the family can
        # claim for them. £70,000 alone is half the band: £703.
        pytest.param([(70_000, 20), (20_000, 17)], [703, 0], id="17, nothing entered"),
        # The family can still claim until the terminal date (SI 2006/223
        # reg. 7), so age and schooling alone do not decide.
        pytest.param(
            [
                (55_000, 45),
                (10_000, 18, {"is_before_child_benefit_terminal_date": True}),
            ],
            [0, 0],
            id="school leaver before the terminal date",
        ),
    ],
)
def test_joint_charge_leaves_out_whom_the_benefit_is_paid_for(members, charge):
    assert benefit_and_charges(*members) == (ONE_CHILD, charge)


@pytest.mark.parametrize(
    "members, charge",
    [
        # £90,000 is over £80,000, so all of it.
        pytest.param(
            [(70_000, 22), (20_000, 17, NO_SCHOOL), (0, 1)],
            [1_406, 0, 0],
            id="partner of 17",
        ),
        pytest.param(
            [(20_000, 18, NO_SCHOOL), (70_000, 22), (0, 1)],
            [0, 1_406, 0],
            id="partner of 18",
        ),
        pytest.param(
            [(40_000, 18, SCHOOL), (30_000, 18, SCHOOL), (0, 0)],
            [703, 0, 0],
            id="two pupils with a baby",
        ),
        # The option counts everyone who isn't a dependent child, so a grown
        # child counts: £65,000 is 25%, £351.50.
        pytest.param(
            [(55_000, 45), (10_000, 20, SCHOOL), (0, 10)],
            [351, 0, 0],
            id="grown child of 20",
        ),
        pytest.param(
            [(55_000, 45, PARTNER), (10_000, 20, SCHOOL, NOT_PARTNER), (0, 10)],
            [0, 0, 0],
            id="grown child of 20, claimant entered",
        ),
    ],
)
def test_joint_charge_counts_who_is_not_a_child_of_the_family(members, charge):
    assert benefit_and_charges(*members) == (ONE_CHILD, charge)


@pytest.mark.parametrize(
    "parent, pupil, charge",
    [
        ((), (NOT_PARTNER,), [0, 0]),
        ((NOT_PARTNER,), (NOT_PARTNER,), [0, 0]),
        ((PARTNER,), (), [0, 0]),
        ((PARTNER,), (NOT_PARTNER,), [0, 0]),
        # Entered as the partner, the pupil counts: 25% of £1,406.
        ((PARTNER,), (PARTNER,), [351, 0]),
    ],
)
@pytest.mark.parametrize("age", [45, 32])
def test_joint_charge_counts_a_pupil_only_as_an_entered_partner(
    age, parent, pupil, charge
):
    assert (
        charge_between_ordinary_homes(
            (55_000, age, PARENT, *parent), (10_000, 17, SCHOOL, *pupil)
        )
        == charge
    )


@pytest.mark.parametrize("entry", [PARTNER, CHILD, HEAD, PARENT])
def test_another_familys_entries_do_not_change_who_counts(entry):
    # An entry fills the other family's blanks with false.
    beside = [(45_000, 45, entry), (45_000, 43)]
    pupil = [(55_000, 45), (10_000, 18, SCHOOL)]
    assert benefit_and_charges(*pupil, beside=beside)[1] == [0, 0]
    students = side_by_side(
        case=home((50_000, 18, SCHOOL), (40_000, 18, SCHOOL)),
        beside=home((26_000, 40, entry), (24_000, 40)),
    )
    sim = construct(students, {HOUSEHOLD_HICBC: {"2026": True}})
    # £90,000 between the two students, £50,000 at most beside them.
    assert money(sim, "CB_HITC", 2026).tolist() == [0, 1_406, 0, 0, 0, 0]


def test_two_families_in_one_home_are_charged_apart():
    pupil = awarded_family((55_000, 45), (10_000, 18, SCHOOL))
    lodgers = awarded_family((35_000, 40), (35_000, 40), (0, 4))
    both = side_by_side(pupil=pupil, lodgers=lodgers)
    both["households"] = {"household": {"members": list(both["people"])}}
    sim = construct(both, {HOUSEHOLD_HICBC: {"2026": True}})
    # £55,000 is under £60,000. £70,000 is charged half.
    assert sorted(money(sim, "CB_HITC", 2026).tolist()) == [0, 0, 0, 0, 703]
    assert money(sim, "CB_HITC", 2026)[:2].tolist() == [0, 0]


def test_a_pupil_changes_nothing_outside_the_switch():
    members = [(55_000, 45), (90_000, 18, SCHOOL)]
    assert benefit_and_charges(*members, years=(2027,)) == benefit_and_charges(
        *members, years=()
    )
