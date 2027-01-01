"""UC Schedule 4, paragraphs 9 and 11 (NI paragraphs 8 and 10)."""

import pytest

from policyengine_uk import Simulation


HEAD = "HOUSEHOLD_HEAD_FAMILY"
OTHER = "OTHER_JOINT_OCCUPIERS"


def home(soldier, ben_first, gap=21, history=HEAD, reverse=False):
    tenants = ["ben", "ava"] if ben_first else ["ava", "ben"]
    ages = {"ava": 62 if soldier else 48, "ben": 49}
    family = (
        {"dee": 21 + gap, "sam": 21}
        if soldier
        else {"pat": 25, "quinn": 26, "child": 4}
    )
    members = list(family)
    if reverse:
        members.reverse()
    names = tenants + members
    people = {
        name: {
            "age": {2026: (ages | family)[name]},
            "is_claimant_or_partner": {2026: name not in ("sam", "child")},
        }
        for name in names
    }
    people["ava"]["is_household_head"] = {2026: True}
    for name in members:
        people[name]["uc_non_dependant_first_treated_by"] = {
            2026: OTHER if name == "quinn" else history if name == "child" else HEAD
        }
    if soldier:
        people["sam"]["is_away_on_armed_forces_operations"] = {2026: True}
    else:
        for parent in ("pat", "quinn"):
            people[parent]["is_parent"] = {2026: True}
        people["pat"]["is_hospital_patient_for_over_52_weeks"] = {2026: True}
    units = {
        name: {
            "members": members if name == "family" else [name],
            "is_uc_eligible": {2026: name != "family"},
            "claims_universal_credit": {2026: name != "family"},
        }
        for name in tenants + ["family"]
    }
    units["ben"]["liable_for_share_of_household_rent"] = {2026: True}
    household = {
        "members": names,
        "rent": {2026: 27_000},
        "tenure_type": {2026: "RENT_PRIVATELY"},
        "brma": {2026: "MAIDSTONE"},
    }
    return dict(people=people, benunits=units, households={"home": household})


@pytest.mark.parametrize("ben_first", [False, True])
def test_soldier_with_non_renting_parent(ben_first):
    sim = Simulation(situation=home(True, ben_first))
    claims = sim.calculate("uc_non_dependant_claim", 2026)
    assert list(claims) == [0, 0, 1 + ben_first, 0]
    # Only Dee counts. Ava gets (905 - 96.55) × 12, Ben gets 750 × 12.
    amounts = [9_701.4000, 9_000.0000]
    assert sim.calculate("uc_housing_costs_element", 2026)[:2] == pytest.approx(
        amounts[::-1] if ben_first else amounts, abs=0.001
    )


@pytest.mark.parametrize("ben_first", [True, False])
def test_child_follows_resident_parent(ben_first):
    sim = Simulation(situation=home(False, ben_first))
    ben = 1 if ben_first else 2
    assert list(sim.calculate("uc_non_dependant_claim", 2026)) == [0, 0, 0, ben, ben]
    # One room for Ava. Ben's three rooms cover his half of the rent.
    amounts = [9_000.0000, 13_500.0000]
    assert sim.calculate("uc_housing_costs_element", 2026)[:2] == pytest.approx(
        amounts[::-1] if ben_first else amounts, abs=0.001
    )


def test_parent_age_gap_and_residence_in_shared_homes():
    data = dict(people={}, benunits={}, households={})
    expected = {}
    for reverse in (False, True):
        for gap in (0, 15.99, 16, 16.01, None):
            for setting in ("council", "belfast"):
                prefix = str(len(data["households"]))
                soldier = gap is not None
                case = home(soldier, reverse, gap, reverse=reverse)
                household = case["households"]["home"]
                if setting == "council":
                    household["tenure_type"] = {2026: "RENT_FROM_COUNCIL"}
                else:
                    household["region"] = {2026: "NORTHERN_IRELAND"}
                    household["brma"] = {2026: "BELFAST"}
                if soldier:
                    # A claimant old enough to be a parent or stepparent
                    # keeps Sam in this family. A peer does not.
                    expected[prefix + "sam"] = 0 if gap >= 16 else 1 + reverse
                    case["people"]["sam"]["is_parent"] = {2026: False}
                    if gap == 16:
                        # Dee is the stepparent. The younger claimant alone
                        # would not meet the model's age-gap assumption.
                        case["people"]["partner"] = {
                            "age": {2026: 36},
                            "is_claimant_or_partner": {2026: True},
                            "is_parent": {2026: True},
                        }
                        household["members"].append("partner")
                        family = case["benunits"]["family"]["members"]
                        family.insert(0 if reverse else len(family), "partner")
                else:
                    # Mirror the history so the absent parent names Ben.
                    for name in ("pat", "child"):
                        case["people"][name]["uc_non_dependant_first_treated_by"] = {
                            2026: OTHER
                        }
                    case["people"]["quinn"]["uc_non_dependant_first_treated_by"] = {
                        2026: HEAD
                    }
                    expected[prefix + "child"] = 1 + reverse
                for group, records in case.items():
                    for name, facts in records.items():
                        if "members" in facts:
                            facts["members"] = [prefix + m for m in facts["members"]]
                        data[group][prefix + name] = facts
    sim = Simulation(situation=data)
    claims = dict(zip(data["people"], sim.calculate("uc_non_dependant_claim", 2026)))
    assert {name: claims[name] for name in expected} == expected
