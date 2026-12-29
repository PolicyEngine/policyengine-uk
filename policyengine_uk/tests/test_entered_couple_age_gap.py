"""A couple entered as one is a couple, whatever the age gap.

Without such an entry, a member 20 or more years younger than the claimant is
presumed to be their child (is_claimant_or_partner). A claimant and partner
claim together (Welfare Reform Act 2012 ss. 2 and 39).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
ENTRIES = [{"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}]


def dated(values):
    return {name: {YEAR: value} for name, value in values.items()}


def situation(*families, reverse=False, rent=6_000, region="NORTH_EAST"):
    """Families of (ages, family inputs, inputs for each person), one home each.
    ``rent`` can be a list, one for each home."""
    rents = rent if isinstance(rent, list) else [rent] * len(families)
    result = {"people": {}, "benunits": {}, "households": {}}
    for i, (ages, family, *inputs) in enumerate(families):
        names = [f"{i}_{j}" for j in range(len(ages))]
        inputs = inputs or [{}] * len(ages)
        for name, age, own in zip(names, ages, inputs):
            result["people"][name] = dated({"age": age, **own})
        order = names[::-1] if reverse else names
        result["benunits"][f"b{i}"] = {"members": order, **dated(family)}
        result["households"][f"h{i}"] = {
            "members": order,
            **dated(
                {
                    "region": region,
                    "tenure_type": "RENT_FROM_COUNCIL",
                    "rent": rents[i],
                    "council_tax": 1_500,
                }
            ),
        }
    return Simulation(situation=result)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", ENTRIES)
def test_an_entered_couple_gets_a_couples_universal_credit(entry, reverse):
    """Twelve months of the joint allowance for 25 or over and of the rent."""
    simulation = situation(((50, 29), entry), ((50, 31), entry), reverse=reverse)
    assert simulation.calculate("is_claimant_or_partner", YEAR).all()
    wide, narrow = simulation.calculate("universal_credit", YEAR)
    assert wide == narrow
    assert wide == pytest.approx(666.97 * 12 + 6_000, abs=0.01)


def test_the_partners_pay_counts():
    inputs = [{"employment_income": 20_000}, {"employment_income": 90_000}, {}]
    simulation = situation(((50, 29, 5), {"is_married": True}, *inputs))
    assert simulation.calculate("universal_credit", YEAR)[0] == 0
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1, 0]


@pytest.mark.parametrize("family", [{}, {"is_married": False}])
def test_without_the_entry_the_younger_is_presumed_a_child(family):
    simulation = situation(((50, 29), family))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


def test_one_familys_entry_leaves_the_others_alone():
    entered = ((50, 29), {"is_married": True})
    others = [((50, 29), {}), ((50, 29, 5), {}), ((40, 38), {}), ((30,), {})]
    together = situation(entered, *others)
    alone = situation(*others)
    for name in ("is_claimant_or_partner", "universal_credit", "household_net_income"):
        n = len(alone.calculate(name, YEAR))
        np.testing.assert_array_equal(
            together.calculate(name, YEAR)[-n:], alone.calculate(name, YEAR), name
        )


def test_the_eldest_other_adult_is_the_partner():
    simulation = situation(((60, 38, 25, 10), {"is_married": True}))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1, 0, 0]


def test_a_partner_found_by_the_other_rules_stays():
    """The flagged parent is the partner, though another adult is older."""
    flagged = [{"is_parent": True}, {}, {"is_parent": True}, {}]
    simulation = situation(((60, 39, 35, 5), {"is_married": True}, *flagged))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0, 1, 0]


def test_supplied_roles_win():
    roles = [{"is_claimant_or_partner": True}, {"is_claimant_or_partner": False}]
    simulation = situation(((50, 29), {"is_married": True}, *roles))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


def test_no_other_adult_leaves_a_single_claimant():
    simulation = situation(
        ((40, 10), {"is_married": True}), ((30,), {"is_couple": True})
    )
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0, 1]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", ENTRIES)
def test_a_grown_child_is_never_the_partner_instead(entry, reverse):
    """A student of 19 beside a partner of 48, and one of 18 beside one of 29."""
    student = {"is_in_full_time_education": True}
    for ages in ((50, 48, 19), (50, 29, 18)):
        simulation = situation((ages, entry, {}, {}, student), reverse=reverse)
        assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [
            1,
            1,
            0,
        ], ages


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("family", [{}, {"relation_type": "SINGLE"}])
def test_a_single_parent_with_a_grown_daughter_does_not_move(family, reverse):
    simulation = situation(((50, 29), family), reverse=reverse)
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


@pytest.mark.parametrize("reverse", [False, True])
def test_an_entry_of_a_couple_counts_beside_one_that_says_single(reverse):
    """Contradictory entries: one that says couple decides."""
    family = {"is_married": True, "relation_type": "SINGLE"}
    simulation = situation(((50, 29), family), reverse=reverse)
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1]


@pytest.mark.parametrize("reverse", [False, True])
def test_a_younger_head_and_an_elder_partner(reverse):
    """The younger is the stated head, so the elder is the partner by the
    other rules, with the entry or without it."""
    head = {"is_benunit_head": True}
    for family in ({}, {"is_married": True}):
        simulation = situation(((29, 50), family, head, {}), reverse=reverse)
        assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1]


# Outside London, 2026-27 (UC Regs 2013 reg 80A(2)(c) and (d)).
SINGLE_CAP, FAMILY_CAP = 14_753, 22_020
JOINT_ALLOWANCE = 666.97 * 12


@pytest.mark.parametrize("entry", ENTRIES[1:])
def test_another_familys_entry_leaves_the_cap_of_joint_claimants(entry):
    """The allowance and the cap count the same claimants."""
    simulation = situation(
        ((50, 29), {"is_married": True}),
        ((50, 31), {}),
        ((50, 29), entry),
        ((50,), {}),
        rent=15_000,
    )
    np.testing.assert_allclose(
        simulation.calculate("universal_credit", YEAR),
        [FAMILY_CAP, FAMILY_CAP, FAMILY_CAP, SINGLE_CAP],
        atol=0.01,
    )


@pytest.mark.parametrize("pounds", [-1, 0, 1])
def test_a_pound_each_side_of_the_joint_cap(pounds):
    rent = FAMILY_CAP - JOINT_ALLOWANCE + pounds
    simulation = situation(
        ((50, 29), {"is_married": True}), ((50, 29), {"is_couple": True}), rent=rent
    )
    np.testing.assert_allclose(
        simulation.calculate("universal_credit", YEAR),
        FAMILY_CAP + min(pounds, 0),
        atol=0.01,
    )


@pytest.mark.parametrize("entry", ENTRIES[1:])
def test_another_familys_entry_leaves_an_entered_couple_a_couple(entry):
    """Rules that read is_couple or relation_type see the couple too."""
    pensioners = ((89, 69), {"is_married": True}, {}, {"state_pension": 5_200})
    alone = situation(pensioners)
    together = situation(pensioners, ((50, 29), entry))
    for name in (
        "is_couple",
        "pension_credit",
        "housing_benefit",
        "council_tax_reduction",
        "household_net_income",
    ):
        assert together.calculate(name, YEAR)[0] == pytest.approx(
            alone.calculate(name, YEAR)[0], abs=0.01
        ), name


@pytest.mark.parametrize("entry", ENTRIES[1:])
def test_a_lone_adult_entered_as_married_stays_single(entry):
    simulation = situation(((40, 10), {"is_married": True}), ((50, 29), entry))
    assert list(simulation.calculate("is_couple", YEAR)) == [False, True]


def test_one_familys_disagreeing_entries_make_a_couple():
    family = {"is_married": True, "relation_type": "SINGLE"}
    simulation = situation(((50, 29), family), rent=15_000)
    assert simulation.calculate("is_couple", YEAR)[0]
    assert simulation.calculate("universal_credit", YEAR)[0] == FAMILY_CAP


@pytest.mark.parametrize("entry", ENTRIES[1:])
@pytest.mark.parametrize("age, partner", [(15, 0), (16, 1), (17, 1)])
def test_a_partner_under_18(entry, age, partner):
    """With a child of 5 they claim jointly from 16 (UC Regs 2013 reg 8(1)(e)):
    12 months of the joint allowance and of a child element, and the rent."""
    simulation = situation(((35, age, 5), entry))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, partner, 0]
    if partner:
        assert simulation.calculate("universal_credit", YEAR)[0] == pytest.approx(
            JOINT_ALLOWANCE + 303.94 * 12 + 6_000, abs=0.01
        )


def test_a_married_parent_keeps_a_child_of_17():
    """The spouse may live elsewhere, so marriage alone makes no partner of it."""
    simulation = situation(((40, 17), {"is_married": True}))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


@pytest.mark.parametrize("care_hours, single", [(0, True), (35, False)])
def test_a_partner_of_17_without_a_child(care_hours, single):
    """A joint claimant only within reg 8, here as a carer (reg 8(1)(c)). If
    not, the elder claims as a single person (reg 3(3)(a))."""
    partner = {"care_hours": care_hours, "current_education": "NOT_IN_EDUCATION"}
    simulation = situation(((35, 17), {"relation_type": "COUPLE"}, {}, partner))
    single_cap = simulation.calculate("is_uc_benefit_cap_single_claimant_rate", YEAR)
    assert single_cap[0] == single
    allowance = simulation.calculate("uc_standard_allowance", YEAR)[0]
    assert allowance == pytest.approx(
        424.90 * 12 if single else JOINT_ALLOWANCE, abs=0.01
    )


def test_an_unmarried_couple_stays_unmarried():
    """The other family leaves `is_married` out, so it counts as married, as it
    does alone."""
    family = {"is_couple": True, "is_married": False}
    simulation = situation(((50, 29), family), ((50, 29), {"relation_type": "COUPLE"}))
    assert list(simulation.calculate("is_couple", YEAR)) == [True, True]
    assert list(simulation.calculate("is_married", YEAR)) == [False, True]


@pytest.mark.parametrize("before, after", [(29, 10), (10, 29)])
def test_ages_set_after_the_entries_were_joined_count(before, after):
    simulation = situation(
        ((50, before), {"is_married": True}), ((50, 29), {"is_couple": True})
    )
    simulation.set_input("age", YEAR, np.array([50, after, 50, 29]))
    roles = [1, int(after == 29), 1, 1]
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == roles


NOT_A_COUPLE = [{"relation_type": "SINGLE"}, {"is_couple": False}]
LONDON_SINGLE_CAP, LONDON_FAMILY_CAP = 16_967, 25_323


@pytest.mark.parametrize("beside_a_couple", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", NOT_A_COUPLE)
@pytest.mark.parametrize(
    "region, single_cap, family_cap",
    [
        ("NORTH_EAST", SINGLE_CAP, FAMILY_CAP),
        ("LONDON", LONDON_SINGLE_CAP, LONDON_FAMILY_CAP),
    ],
)
def test_two_adults_entered_as_single_have_a_single_cap(
    region, single_cap, family_cap, entry, reverse, beside_a_couple
):
    """One is a single claimant (UC Regs 2013 reg 80A(2)(a) and (c)), with rent
    a pound below, on and above each cap.

    In law the elder of 50 has 12 x (424.90 - 96.55) and the rent, which is
    over the single cap at the three higher rents. At the lower ones the
    model still counts the joint allowance.
    """
    rents = [
        cap - JOINT_ALLOWANCE + pounds
        for cap in (single_cap, family_cap)
        for pounds in (-1, 0, 1)
    ]
    assert 12 * (424.90 - 96.55) + rents[3] > single_cap
    home = ((50, 31), entry)
    options = dict(reverse=reverse, region=region)
    if beside_a_couple:
        others = [((50, 29), {"is_married": True}), ((50, 29), {"is_couple": True})]
        others += [((50, 29), {"relation_type": "COUPLE"}), ((50, 31), {})]
        simulation = situation(
            *[home] * 6, *others, rent=rents + [rents[5]] * 4, **options
        )
        awards = simulation.calculate("universal_credit", YEAR)
        np.testing.assert_allclose(awards[6:], family_cap, atol=0.01)
        awards = awards[:6]
    else:
        awards = [
            situation(home, rent=rent, **options).calculate("universal_credit", YEAR)[0]
            for rent in rents
        ]
    np.testing.assert_allclose(awards, [single_cap - 1] + [single_cap] * 5, atol=0.01)


@pytest.mark.parametrize(
    "family",
    [
        {"relation_type": "SINGLE", "is_married": True},
        {"relation_type": "SINGLE", "is_couple": True},
        {"relation_type": "COUPLE", "is_couple": False},
    ],
)
def test_an_entry_of_a_couple_wins_for_the_cap(family):
    for others in ([], [((50, 31), {"relation_type": "SINGLE"})]):
        awards = situation(((50, 31), family), *others, rent=15_000).calculate(
            "universal_credit", YEAR
        )
        assert list(awards) == [FAMILY_CAP] + [SINGLE_CAP] * len(others)


def test_joint_claimants_entered_as_such_have_the_joint_cap():
    """Entered claimants decide, whatever else the family entered."""
    claimant = {"is_uc_claimant": True}
    family = ((50, 29), {"relation_type": "SINGLE"}, claimant, claimant)
    simulation = situation(family, rent=15_000)
    assert simulation.calculate("universal_credit", YEAR)[0] == FAMILY_CAP


def test_a_later_entry_for_every_family_counts():
    """An array gives every family a value, also those that had none."""
    simulation = situation(((50, 31), {}), ((50, 31), {"is_couple": True}), rent=15_000)
    np.testing.assert_array_equal(
        simulation.calculate("universal_credit", YEAR), [FAMILY_CAP] * 2
    )
    simulation.set_input("is_couple", YEAR, np.array([False, True]))
    np.testing.assert_array_equal(
        simulation.calculate("universal_credit", YEAR), [SINGLE_CAP, FAMILY_CAP]
    )
