"""Two separate claims need two benefit units (WRA 2012, section 2)."""

import warnings
from unittest.mock import patch

import pytest

from policyengine_uk import Simulation


def home(ages=(50, 31), **entries):
    people = {f"p{i}": {"age": {2026: age}} for i, age in enumerate(ages)}
    return {
        "people": people,
        "benunits": {"family": {"members": list(people), **entries}},
        "households": {"home": {"members": list(people)}},
    }


def build(data):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        simulation = Simulation(situation=data)
    return simulation, [
        str(w.message) for w in caught if "benefit unit of their own" in str(w.message)
    ]


@pytest.mark.parametrize(
    "entries",
    [
        {"relation_type": {2026: "SINGLE"}},
        {"is_couple": {2026: False}},
        {"relation_type": {2026: "SINGLE"}, "is_couple": {2026: False}},
        {"is_couple": {2027: False, 2026: False}},
        {"is_couple": {"2026-02": False, "2026-01": False}},
    ],
)
def test_warn_once_for_the_first_year(entries):
    _, messages = build(home(**entries))
    (message,) = messages
    assert "family" in message and "2026" in message
    assert "same household" in message


@pytest.mark.parametrize(
    "entries",
    [
        {},
        {"is_married": {2026: False}},
        {"is_couple": {2026: True}},
        {"relation_type": {2026: "COUPLE"}, "is_couple": {2026: False}},
        {"is_married": {2026: True}, "relation_type": {2026: "SINGLE"}},
        {"is_married": {2026: False}, "is_couple": {2026: True}},
    ],
)
def test_no_conflict(entries):
    assert not build(home(**entries))[1]


def test_only_the_family_that_entered_single():
    data = home((45, 40, 50, 31, 29))
    data["benunits"] = {
        "omitted": {"members": ["p0", "p1"]},
        "three": {"members": ["p2", "p3", "p4"], "is_couple": {2026: False}},
    }
    _, messages = build(data)
    (message,) = messages
    assert "three" in message and "omitted" not in message
    data["people"]["p3"]["age"] = {2026: 10}
    assert not build(data)[1]


def test_parent_and_child():
    assert not build(home((50, 10), is_couple={2026: False}))[1]


@pytest.mark.parametrize(
    "entry",
    [
        {"is_couple": {"year:2026:2": False}},
        {"relation_type": {"year:2026:2": "SINGLE"}},
    ],
)
def test_an_entry_for_two_years_at_once(entry):
    # Roles are worked out for one year at a time, so the check leaves out an
    # entry for more. It must not stop the neighbour's calculation either.
    data = home((25, 40))
    data["benunits"] = {
        "single": {"members": ["p0"], **entry},
        "neighbour": {"members": ["p1"]},
    }
    simulation, messages = build(data)
    assert not messages
    # UC Regulations 2013, reg 36: £424.90 x 12 each.
    assert simulation.calculate("universal_credit", 2026).tolist() == (
        pytest.approx([5_098.80, 5_098.80], abs=0.01)
    )


def test_a_later_year_is_checked_beside_an_entry_for_two_years():
    entries = {"year:2026:2": True, "2028": False}
    data = home(is_couple=entries)
    for person in data["people"].values():
        person["age"][2028] = person["age"][2026] + 2
    (message,) = build(data)[1]
    assert "2028" in message


def test_an_entry_for_two_years_is_checked_itself():
    data = home(is_couple={"year:2026:2": False, "2028": False})
    (message,) = build(data)[1]
    assert "in 2026 was entered as single" in message


def test_separate_claims():
    data = home()
    data["benunits"] = {
        name: {"members": [name], "is_couple": {2026: False}} for name in data["people"]
    }
    assert not build(data)[1]


@pytest.mark.parametrize("partner", [True, False])
def test_entered_roles_settle_it(partner):
    data = home(is_couple={2026: False})
    for person, role in zip(data["people"].values(), [True, partner]):
        person["is_claimant_or_partner"] = {2026: role}
    assert not build(data)[1]


def cached(sim):
    return {
        (name, period): holder.get_array(period).tobytes()
        for population in sim.populations.values()
        for name, holder in population._holders.items()
        for period in holder.get_known_periods()
    }


def test_identical_to_build_without_warning():
    data = home(relation_type={2026: "SINGLE"})
    data["households"]["home"].update(
        rent={2026: 6000}, tenure_type={2026: "RENT_FROM_COUNCIL"}
    )
    with patch("policyengine_uk.utils.entered_couples._warn_two_singles"):
        original = Simulation(situation=data)
    checked, messages = build(data)
    assert messages
    assert cached(checked) == cached(original)
    for variable in (
        "is_claimant_or_partner",
        "universal_credit",
        "pension_credit",
        "household_net_income",
    ):
        assert (
            checked.calculate(variable, 2026).tobytes()
            == original.calculate(variable, 2026).tobytes()
        )
    assert cached(checked) == cached(original)


def test_monthly_entry_respects_the_years_couple_entry():
    data = home(is_couple={"2026-02": False}, is_married={2026: True})
    assert not build(data)[1]


def test_use_roles_already_found_when_joining_couple_entries():
    data = home((50, 31, 38, 35))
    data["benunits"] = {
        "single": {"members": ["p0", "p1"], "is_couple": {2026: False}},
        "couple": {"members": ["p2", "p3"], "is_married": {2026: True}},
    }
    with patch("policyengine_uk.utils.entered_couples._warn_two_singles") as check:
        Simulation(situation=data)
    assert list(check.call_args.args[2].values())[0].tolist() == [2, 2]
    _, messages = build(data)
    (message,) = messages
    assert "'single'" in message
