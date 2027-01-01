"""A joint claim under UC Regulations 2013 reg. 36, in each covered year."""

import pandas as pd
import pytest
from policyengine_core.periods import period

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.entered_couples import couple_entry, is_entered_as_single

ROLES = "is_claimant_or_partner"
INPUTS = ("is_couple", "relation_type", "is_married", ROLES)
SPAN = "year:2026:2"


def homes(ages=(55, 25)):
    data = {"people": {}, "benunits": {}, "households": {}}
    for home in ("entered", "omitted"):
        names = [f"{home}{age}" for age in ages]
        for name, age in zip(names, ages):
            data["people"][name] = {"age": {2026: age, 2027: age}}
        data["benunits"][home] = {"members": names}
        data["households"][home] = {"members": names}
    return data


def enter(data, name, entries):
    family = data["benunits"]["entered"]
    if name == ROLES:
        for member in family["members"]:
            data["people"][member][name] = entries.copy()
    else:
        family[name] = entries


@pytest.mark.parametrize("name", INPUTS)
@pytest.mark.parametrize("ages", [(55, 25), (25, 55)])
@pytest.mark.parametrize("months", [False, True])
def test_joint_claim(name, ages, months):
    data = homes(ages)
    value = "COUPLE" if name == "relation_type" else True
    dates = ["month:2026-01:12", "month:2027-01:12"] if months else [SPAN]
    enter(data, name, dict.fromkeys(dates, value))
    sim = Simulation(situation=data)
    population = sim.persons if name == ROLES else sim.populations["benunit"]
    for year in (2026, 2027):
        given, _ = couple_entry(population, name, period(year))
        assert given.tolist() == (
            [True, True, False, False] if name == ROLES else [True, False]
        )
        assert sim.calculate(ROLES, year)[:2].all()
        if not months:
            assert sim.calculate(ROLES, year)[2:].tolist() == [
                age == 55 for age in ages
            ]
        assert sim.calculate("is_couple", year).tolist() == [True, False]
        assert not is_entered_as_single(sim.populations["benunit"], period(year)).any()
    # Regulation 36, either aged 25 or over, £666.97 x 12 = £8,003.64.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        8003.6400, abs=0.001
    )


@pytest.mark.parametrize("name", INPUTS)
def test_exact_year_first(name):
    data = homes()
    yes, no = ("COUPLE", "SINGLE") if name == "relation_type" else (True, False)
    enter(data, name, {SPAN: yes, 2027: no})
    sim = Simulation(situation=data)
    assert sim.calculate(ROLES, 2026)[:2].all()
    assert not sim.calculate(ROLES, 2027)[1]


@pytest.mark.parametrize("name", INPUTS)
def test_dataset(name):
    dataset = UKSingleYearDataset(
        fiscal_year=2026,
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4],
                "person_benunit_id": [1, 1, 2, 2],
                "person_household_id": [1, 1, 2, 2],
                "age": [55, 25, 55, 25],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [1, 1],
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
    )
    model = Microsimulation(dataset=dataset)
    values = [True, False] if name != "relation_type" else ["COUPLE", "SINGLE"]
    model.set_input(name, SPAN, [True, True, True, False] if name == ROLES else values)
    for year in (2026, 2027):
        assert model.calculate(ROLES, year).tolist() == [True, True, True, False]


@pytest.mark.parametrize(
    "name, value", [("is_couple", False), ("relation_type", "SINGLE")]
)
def test_single_warning(name, value):
    data = homes((40, 38))
    enter(data, name, {SPAN: value})
    with pytest.warns(UserWarning, match="entered.*2026.*as single"):
        sim = Simulation(situation=data)
    for year in (2026, 2027):
        single = is_entered_as_single(sim.populations["benunit"], period(year))
        assert single.tolist() == [True, False]


@pytest.mark.parametrize("name", INPUTS)
def test_partial_year(name):
    data = homes()
    enter(data, name, {"2026-03": "COUPLE" if name == "relation_type" else True})
    assert Simulation(situation=data).calculate(ROLES, 2026).tolist() == [
        True,
        False,
        True,
        False,
    ]


@pytest.mark.parametrize("name", INPUTS)
def test_another_homes_exact_year_does_not_hide_a_longer_entry(name):
    data = homes()
    enter(data, name, {SPAN: "COUPLE" if name == "relation_type" else True})
    other = data["benunits"]["omitted"]
    if name == ROLES:
        for member in other["members"]:
            data["people"][member][name] = {2027: False}
    else:
        other[name] = {2027: "SINGLE" if name == "relation_type" else False}
    sim = Simulation(situation=data)
    assert sim.calculate(ROLES, 2027)[:2].all()
    assert sim.calculate("is_couple", 2027).tolist() == [True, False]


def test_not_married_for_several_years():
    data = homes()
    data["people"]["entered55"]["employment_income"] = {SPAN: 36_000}
    enter(data, "is_couple", {SPAN: True})
    enter(data, "is_married", {SPAN: False})
    sim = Simulation(situation=data)
    for year in (2026, 2027):
        assert sim.calculate("is_couple", year).tolist() == [True, False]
        assert not sim.calculate("is_married", year).any()
    # ITA 2007 s. 55B: no transfer. 20% of £36,000 - £12,570 = £4,686.
    assert sim.calculate("income_tax", 2026)[0] == pytest.approx(4686.0000, abs=0.001)


@pytest.mark.parametrize("ages", [(55, 30, 25), (25, 30, 55), (30, 55, 25)])
def test_two_named_partners_beside_a_grown_child(ages):
    data = homes(ages)
    data["people"]["entered30"]["employment_income"] = {SPAN: 12_000}
    enter(data, "is_couple", {SPAN: True})
    for age in (55, 25):
        data["people"][f"entered{age}"][ROLES] = {SPAN: True}
    sim = Simulation(situation=data)
    for year in (2026, 2027):
        assert sim.calculate(ROLES, year)[:3].tolist() == [age != 30 for age in ages]
    # Reg. 36: £666.97 x 12. The grown child is no part of the claim.
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        8003.6400, abs=0.001
    )


@pytest.mark.parametrize(
    "ages, entered, pay, claimants, award",
    [
        # Reg. 36: £424.90 x 12 for a single claimant, £666.97 x 12 for two.
        ((55, 25), {55: False}, {}, {25}, 5098.8000),
        ((40, 21), {21: False}, {}, {40}, 5098.8000),
        ((55, 25, 37), {37: False}, {}, {55, 25}, 8003.6400),
        ((55, 25, 37), {37: False}, {37: 12_000}, {55, 25}, 8003.6400),
        ((50, 31, 33), {33: False}, {}, {50, 31}, 8003.6400),
        ((55, 25, 30), {25: True}, {30: 12_000}, {55, 25}, 8003.6400),
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_a_role_left_out(ages, entered, pay, claimants, award, reverse):
    data = homes(ages[::-1] if reverse else ages)
    if len(claimants) == 2:
        enter(data, "is_couple", {SPAN: True})
    for age, role in entered.items():
        data["people"][f"entered{age}"][ROLES] = {SPAN: role}
    for age, amount in pay.items():
        data["people"][f"entered{age}"]["employment_income"] = {SPAN: amount}
    sim = Simulation(situation=data)
    members = ages[::-1] if reverse else ages
    for year in (2026, 2027):
        roles = sim.calculate(ROLES, year)[: len(ages)]
        assert {a for a, role in zip(members, roles) if role} == claimants
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(award, abs=0.001)


def test_marriage_beside_a_grown_child_left_out():
    data = homes((55, 25, 37))
    data["people"]["entered55"]["employment_income"] = {SPAN: 36_000}
    data["people"]["entered55"]["is_benunit_head"] = {SPAN: True}
    data["people"]["entered25"][ROLES] = {SPAN: True}
    enter(data, "is_married", {SPAN: True})
    sim = Simulation(situation=data)
    # ITA 2007 s. 55B: £4,686 less 20% of £1,260.
    assert sim.calculate("income_tax", 2026)[0] == pytest.approx(4434.0000, abs=0.001)


def test_the_latest_of_two_longer_entries_counts():
    data = homes()
    enter(data, "is_couple", {"year:2025:3": False, SPAN: True})
    sim = Simulation(situation=data)
    assert sim.calculate("is_couple", 2026)[0]
    assert sim.calculate("is_couple", 2027)[0]


def test_a_marriage_entered_later_for_every_family():
    data = homes()
    enter(data, "is_married", {2026: True})
    sim = Simulation(situation=data)
    sim.set_input("is_married", 2026, [True, True])
    assert sim.calculate(ROLES, 2026).all()
