"""Synthetic social rent examples under HB B13 and UC Schedule 4."""

from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

UC = "uc_housing_costs_element"
HB = "housing_benefit_entitlement"


def home(rooms, year=2026, tenure="RENT_FROM_COUNCIL", age=62):
    return {
        "people": {"tenant": {"age": {year: age}}},
        "benunits": {
            "family": {
                "members": ["tenant"],
                "housing_benefit_applicable_income": {year: 0},
            }
        },
        "households": {
            "home": {
                "members": ["tenant"],
                "local_authority": {year: "MAIDSTONE"},
                "tenure_type": {year: tenure},
                "rent": {year: 9_600},
                "num_bedrooms": {year: rooms},
            }
        },
    }


def test_single_tenant_with_one_spare_bedroom():
    sim = Simulation(situation=home(2))
    assert sim.calculate("uc_housing_costs_element", 2026)[0] == 8_256


def check(data, uc, hb, year=2026):
    sim = Simulation(situation=data)
    np.testing.assert_allclose(sim.calculate(UC, year), uc, atol=0.001)
    np.testing.assert_allclose(sim.calculate(HB, year), hb, atol=0.001)
    return sim


@pytest.mark.parametrize(
    "rooms,amount", [(0, 9600), (1, 9600), (2, 8256), (3, 7200), (4, 7200)]
)
def test_housing_association(rooms, amount):
    sim = check(home(rooms, tenure="RENT_FROM_HA"), amount, amount)
    for name in ["rent", "uc_eligible_rent", "housing_benefit_eligible_rent"]:
        assert sim.calculate(name, 2026)[0] == 9_600


@pytest.mark.parametrize("year", range(2015, 2027))
def test_housing_benefit_history(year):
    # A continuing claim, before migration to UC.
    data = home(2, year, age=40)
    data["people"]["tenant"]["housing_benefit_reported"] = {year: 9600}
    data["benunits"]["family"]["would_claim_uc"] = {year: False}
    sim = Simulation(situation=data)
    assert sim.calculate(HB, year)[0] == 8_256
    assert sim.calculate("housing_benefit", year)[0] == 8_256


def add_person(data, name, age, *, family="family", male=True):
    data["people"][name] = {"age": {2026: age}, "is_male": {2026: male}}
    data["households"]["home"]["members"].append(name)
    data["benunits"].setdefault(family, {"members": []})["members"].append(name)


def test_joint_tenants():
    data = home(3)
    data["people"]["tenant"]["is_household_head"] = {2026: True}
    add_person(data, "second", 40, family="second")
    data["benunits"]["second"].update(
        liable_for_share_of_household_rent={2026: True},
        housing_benefit_applicable_income={2026: 0},
    )
    # UC para 35(4) divides £9,600 by two. HB B13 reduces £9,600
    # by 14% for the one spare room before dividing the £8,256.
    check(data, [4800, 4800], [4128, 4128])


def test_opposite_sexes_at_ten():
    data = home(4, age=40)
    add_person(data, "partner", 40)
    add_person(data, "girl", 9, male=False)
    add_person(data, "boy", 10)
    check(data, 8256, 8256)


def test_overnight_carer():
    data = home(2)
    data["people"]["tenant"]["meets_lha_overnight_care_condition"] = {2026: True}
    check(data, 9600, 9600)


def test_non_dependant_contributes_after_reduction():
    data = home(3)
    data["people"]["tenant"]["is_household_head"] = {2026: True}
    add_person(data, "adult", 30, family="adult")
    data["benunits"]["family"]["housing_benefit_non_dep_deductions"] = {2026: 520}
    sim = Simulation(situation=data)
    assert sim.calculate(UC, 2026)[0] == pytest.approx(8256 - 12 * 96.55, abs=0.001)
    assert sim.calculate(HB, 2026)[0] == 8256 - 520


@pytest.mark.parametrize("year", [2015, 2019, 2026])
def test_mixed_age_hb(year):
    data = home(2, year, age=55)
    # Explicit roles prevent the age gap being inferred as parent and child.
    data["people"]["tenant"]["is_claimant_or_partner"] = {year: True}
    data["people"]["partner"] = {
        "age": {year: 75},
        "is_claimant_or_partner": {year: True},
    }
    data["benunits"]["family"]["members"].append("partner")
    data["households"]["home"]["members"].append("partner")
    sim = Simulation(situation=data)
    assert sim.calculate("is_couple", year)[0]
    assert sim.calculate(HB, year)[0] == 9600


@pytest.mark.parametrize(
    "fact, value, uc, hb",
    [
        ("is_shared_ownership_tenancy", True, 9600, 9600),
        ("meets_sanctuary_scheme_exemption", True, 9600, 9600),
        ("in_specified_or_temporary_accommodation", True, 0, 9600),
        ("housing_benefit_protected_social_rent", 9000, 8256, 9000),
        ("housing_benefit_protected_social_rent", 8000, 8256, 8256),
    ],
)
def test_protection(fact, value, uc, hb):
    data = home(2)
    data["benunits"]["family"][fact] = {2026: value}
    check(data, uc, hb)


@pytest.mark.parametrize(
    "year,uc,hb",
    [(2019, 9600, 9600), (2021, 9600, 9600), (2024, 9600, 9600), (2026, 9600, 9600)],
)
def test_northern_ireland(year, uc, hb):
    data = home(2, year, age=40)
    data["households"]["home"]["country"] = {year: "NORTHERN_IRELAND"}
    check(data, uc, hb, year)


def fewest_rooms(children):
    """Enumerate possible pairings independently of the model's age bands."""
    if not children:
        return 0
    (age, male), *rest = children
    options = [fewest_rooms(rest)]
    for i, (other_age, other_male) in enumerate(rest):
        if male == other_male or max(age, other_age) < 10:
            options.append(fewest_rooms(rest[:i] + rest[i + 1 :]))
    return 1 + min(options)


def test_300_homes():
    rng = Random(3654)
    data = {"people": {}, "benunits": {}, "households": {}}
    expected = []
    for i in range(300):
        children = [
            (rng.randint(1, 15), rng.choice([True, False]))
            for _ in range(rng.randrange(7))
        ]
        rooms = rng.randrange(8)
        rent = rng.randint(40, 200) * 100
        tenure = rng.choice(["RENT_FROM_HA", "RENT_FROM_COUNCIL"])
        case = home(rooms, tenure=tenure, age=40)
        case["households"]["home"]["rent"] = {2026: rent}
        if rng.choice([True, False]):
            add_person(case, "partner", 39)
        for j, (age, male) in enumerate(children):
            add_person(case, f"child{j}", age, male=male)
        for group, items in case.items():
            for name, facts in items.items():
                if "members" in facts:
                    facts["members"] = [f"{i}_{m}" for m in facts["members"]]
                data[group][f"{i}_{name}"] = facts
        spare = rooms - (1 + fewest_rooms(children))
        expected.append(rent * (100 if spare <= 0 else 86 if spare == 1 else 75) // 100)
    check(data, expected, expected)


def test_five_rooms_allowed_without_private_limit():
    data = home(6, age=40)
    for i in range(4):
        add_person(data, f"young{i}", 16 + i)
        data["people"][f"young{i}"]["is_claimant_or_partner"] = {2026: False}
    data["people"]["tenant"]["is_claimant_or_partner"] = {2026: True}
    data["benunits"]["family"].update(
        housing_benefit_non_dep_deductions={2026: 0}, uc_non_dep_deductions={2026: 0}
    )
    check(data, 8256, 8256)


def test_pensioner_hb():
    sim = Simulation(situation=home(3, age=75))
    assert sim.calculate(HB, 2026)[0] == 9600


def test_private_and_unknown_bedrooms_in_mixed_batch():
    # The fractional amounts must survive the zero-bedroom route exactly.
    data = {"people": {}, "benunits": {}, "households": {}}
    for name, rooms, tenure in [
        ("unknown", 0, "RENT_FROM_COUNCIL"),
        ("private", 4, "RENT_PRIVATELY"),
        ("social", 2, "RENT_FROM_COUNCIL"),
    ]:
        data["people"][name] = {"age": {2026: 45}}
        data["benunits"][name] = {
            "members": [name],
            "housing_benefit_applicable_income": {2026: 0},
            "uc_LHA_cap": {2026: 7000},
            "LHA_cap": {2026: 7000},
        }
        data["households"][name] = {
            "members": [name],
            "tenure_type": {2026: tenure},
            "rent": {2026: 9600.37},
            "num_bedrooms": {2026: rooms},
        }
    sim = Simulation(situation=data)
    for benefit in (UC, HB):
        amounts = sim.calculate(benefit, 2026)
        np.testing.assert_array_equal(
            amounts[:2], np.array([9600.37, 7000], dtype=np.float32)
        )
        assert amounts[2] == pytest.approx(9600.37 * 0.86, abs=0.001)


@pytest.mark.parametrize("rooms,amount", [(2, 4800), (3, 4128)])
def test_adult_joint_tenant_in_family(rooms, amount):
    data = home(rooms, age=45)
    add_person(data, "son", 25)
    for member in data["people"].values():
        member["is_liable_for_household_rent"] = {2026: True}
    assert Simulation(situation=data).calculate(HB, 2026)[0] == amount


def two_tenants(rooms, rent_input=None):
    data = home(rooms, age=40)
    data["people"]["tenant"]["is_household_head"] = {2026: True}
    add_person(data, "other", 40, family="other")
    data["benunits"]["other"]["housing_benefit_applicable_income"] = {2026: 0}
    if rent_input:
        group = "people" if rent_input == "personal_rent" else "benunits"
        for member in data[group].values():
            member[rent_input] = {2026: 4800}
    else:
        data["benunits"]["other"]["liable_for_share_of_household_rent"] = {2026: True}
    return data


@pytest.mark.parametrize("age", [8, 16, 17])
def test_placement_with_one_joint_tenant(age):
    data = two_tenants(4)
    add_person(data, "child", age)
    placement = "is_looked_after_child" if age == 17 else "is_placed_for_adoption"
    data["people"]["child"].update(
        {
            placement: {2026: True},
            "is_child_or_qualifying_young_person_for_child_benefit": {2026: True},
        }
    )
    # Both count the carer's room. Only the other tenant counts the child.
    check(data, [4800, 4800], [4128, 4800])


@pytest.mark.parametrize("rent_input", ["personal_rent", "benunit_rent"])
def test_separate_rents(rent_input):
    check(two_tenants(2, rent_input), [4800, 4800], [4800, 4800])


@pytest.mark.parametrize("year", [2015, 2019, 2024, 2026])
@pytest.mark.parametrize("rent_input", [None, "personal_rent", "benunit_rent"])
def test_drawn_shared_homes(year, rent_input):
    rng = Random(3655 + year)
    data = {"people": {}, "benunits": {}, "households": {}}
    expected_hb = []
    # 500 joint tenancies and 250 of each kind of separate bill per year.
    for i in range(500 if rent_input is None else 250):
        rooms = rng.randint(1, 7)
        case = two_tenants(rooms, rent_input)
        dwelling = case["households"]["home"]
        dwelling["tenure_type"] = {
            2026: rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"])
        }
        country = rng.choice(["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
        dwelling["country"] = {2026: country}
        children = []
        for j in range(rng.randrange(5)):
            age, male = rng.randint(1, 15), rng.choice([True, False])
            children.append((age, male))
            add_person(
                case,
                f"child{j}",
                age,
                family=rng.choice(["family", "other"]),
                male=male,
            )
        for group, items in case.items():
            for name, facts in items.items():
                data[group][f"{i}_{name}"] = {
                    key: [f"{i}_{m}" for m in value]
                    if key == "members"
                    else {year: value[2026]}
                    for key, value in facts.items()
                }
        spare = rooms - 2 - fewest_rooms(children)
        cut = rent_input is None and country != "NORTHERN_IRELAND" and spare > 0
        expected_hb.extend([4800 if not cut else 4128 if spare == 1 else 3600] * 2)
    check(data, [4800] * len(expected_hb), expected_hb, year)


def test_protected_rent_without_spare_room():
    data = home(1)
    data["benunits"]["family"]["housing_benefit_protected_social_rent"] = {2026: 12000}
    check(data, 9600, 12000)


def test_protected_rent_without_reported_bedrooms():
    data = home(0)
    del data["households"]["home"]["num_bedrooms"]
    data["benunits"]["family"]["housing_benefit_protected_social_rent"] = {2026: 12000}
    check(data, 9600, 12000)


def test_joint_tenants_in_family_both_need_overnight_care():
    data = home(4, age=45)
    add_person(data, "son", 25)
    for member in data["people"].values():
        member["is_liable_for_household_rent"] = {2026: True}
        member["meets_lha_overnight_care_condition"] = {2026: True}
    assert Simulation(situation=data).calculate(HB, 2026)[0] == 4800


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_liable_son_needs_overnight_care(year):
    data = home(3, year, age=48)
    data["households"]["home"]["rent"] = {year: 10_400}
    data["people"]["son"] = {
        "age": {year: 26},
        "meets_lha_overnight_care_condition": {year: True},
    }
    for person in data["people"].values():
        person["is_liable_for_household_rent"] = {year: True}
    data["households"]["home"]["members"].append("son")
    data["benunits"]["family"]["members"].append("son")
    # Two adults plus one care room. The claimant pays half the rent.
    assert Simulation(situation=data).calculate(HB, year)[0] == pytest.approx(
        5_200, abs=0.01
    )


def test_overnight_care_room_counts_for_both_claims_in_2015():
    data = home(5, 2015)
    dwelling = data["households"]["home"]
    del dwelling["local_authority"]
    dwelling.update(region={2015: "NORTH_EAST"}, rent={2015: 15_600})
    for name, age, reported in [
        ("tenant", 48, 3_900),
        ("son", 26, 0),
        ("other", 39, 7_800),
        ("nondep", 30, 0),
    ]:
        data["people"][name] = {
            "age": {2015: age},
            "is_household_head": {2015: name == "tenant"},
            "is_claimant_or_partner": {2015: name != "son"},
            "is_liable_for_household_rent": {2015: name != "nondep"},
            "meets_lha_overnight_care_condition": {2015: name == "son"},
            "housing_benefit_reported": {2015: reported},
        }
    dwelling["members"] = list(data["people"])
    # Four adults and one care room. Reg 74(5): £14.55 a week, a quarter for
    # the tenant and half for the other tenant, each rounded to the penny.
    deductions = {"tenant": 3.64 * 52, "other": 7.28 * 52, "nondep": 0}
    for name in ("tenant", "other", "nondep"):
        data["benunits"]["family" if name == "tenant" else name] = {
            "members": ["tenant", "son"] if name == "tenant" else [name],
            "benunit_rent": {2015: 0 if name == "nondep" else 7_800},
            "housing_benefit_applicable_income": {2015: 0},
            "housing_benefit_non_dep_deductions": {2015: deductions[name]},
            "would_claim_housing_benefit": {2015: name != "nondep"},
            "would_claim_uc": {2015: False},
        }
    assert Simulation(situation=data).calculate(
        "housing_benefit", 2015
    ) == pytest.approx([3_710.72, 7_421.44, 0], abs=0.01)


@pytest.mark.parametrize("couple", [True, False])
def test_one_care_room_for_couple_or_sole_liable_adult_in_2016(couple):
    data = home(3 if couple else 4, 2016, age=48)
    data["people"]["other"] = {"age": {2016: 40}}
    for name, person in data["people"].items():
        person["is_claimant_or_partner"] = {2016: couple or name == "tenant"}
        person["is_liable_for_household_rent"] = {2016: couple or name == "tenant"}
        person["meets_lha_overnight_care_condition"] = {2016: True}
    data["households"]["home"]["members"].append("other")
    family = data["benunits"]["family"]
    family["members"].append("other")
    family["housing_benefit_non_dep_deductions"] = {2016: 0}
    # One spare room either way. A non-liable adult adds only an ordinary room.
    assert Simulation(situation=data).calculate(HB, 2016)[0] == pytest.approx(
        9_600 * 0.86, abs=0.01
    )
