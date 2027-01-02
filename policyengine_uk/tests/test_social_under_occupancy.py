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


PATIENT = "is_hospital_patient_for_over_52_weeks"


@pytest.mark.parametrize("patient, amount", [(False, 6_000), (True, 5_160)])
@pytest.mark.parametrize("family", ["family", "son"])
def test_a_long_term_patient_leaves_a_spare_bedroom(family, patient, amount):
    # A claimant of 40 in a council flat with two bedrooms, and a son of 25 who
    # has been in hospital for more than 52 weeks. He no longer occupies it as
    # his home (HB Regs 2006 reg 7(17)), so one bedroom is spare: 14% of £6,000
    # comes off (reg B13(3)(a) and (5)).
    data = home(2, age=40)
    data["households"]["home"]["rent"] = {2026: 6_000}
    data["people"]["tenant"].update(
        is_household_head={2026: True}, is_claimant_or_partner={2026: True}
    )
    add_person(data, "son", 25, family=family)
    data["people"]["son"].update(
        {PATIENT: {2026: patient}, "is_claimant_or_partner": {2026: family == "son"}}
    )
    data["benunits"]["family"].update(
        housing_benefit_non_dep_deductions={2026: 0}, uc_non_dep_deductions={2026: 0}
    )
    sim = Simulation(situation=data)
    assert sim.calculate(HB, 2026)[0] == amount
    assert sim.calculate(UC, 2026)[0] == pytest.approx(amount, abs=0.001)


@pytest.mark.parametrize("patients, spare", [(0, 0), (1, 0), (2, 1)])
def test_the_partner_of_a_patient_keeps_a_bedroom(patients, spare):
    # The other couple shares one bedroom of the two. With one of them in
    # hospital the other still needs it. With both away it is spare.
    data = home(2, age=40)
    data["people"]["tenant"]["is_household_head"] = {2026: True}
    data["people"]["tenant"]["is_claimant_or_partner"] = {2026: True}
    for number, name in enumerate(["brother", "partner"]):
        add_person(data, name, 45, family="couple", male=name == "brother")
        data["people"][name].update(
            {
                PATIENT: {2026: number < patients},
                "is_claimant_or_partner": {2026: True},
            }
        )
    data["benunits"]["couple"]["is_married"] = {2026: True}
    data["benunits"]["family"].update(
        housing_benefit_non_dep_deductions={2026: 0}, uc_non_dep_deductions={2026: 0}
    )
    check(data, [9_600 - 1_344 * spare, 0], [9_600 - 1_344 * spare, 0])


def test_the_input_does_nothing_for_the_tenants_own_family():
    # The rules on the tenant's own absence are not modelled.
    data = home(3, age=40)
    add_person(data, "partner", 40, male=False)
    add_person(data, "girl", 12, male=False)
    add_person(data, "boy", 14)
    for name in ["tenant", "partner", "girl", "boy"]:
        data["people"][name][PATIENT] = {2026: True}
    check(data, 9_600, 9_600)


def test_a_patients_care_room_goes_with_them():
    # At home the son of 25 needs his own bedroom and one for his carer.
    for patient, amount in [(False, 9_600), (True, 7_200)]:
        data = home(3)
        data["people"]["tenant"]["is_household_head"] = {2026: True}
        add_person(data, "son", 25, family="son")
        data["people"]["son"].update(
            meets_lha_overnight_care_condition={2026: True},
            **{PATIENT: {2026: patient}},
        )
        data["benunits"]["family"].update(
            housing_benefit_non_dep_deductions={2026: 0},
            uc_non_dep_deductions={2026: 0},
        )
        sim = Simulation(situation=data)
        assert sim.calculate(HB, 2026)[0] == amount
        assert sim.calculate(UC, 2026)[0] == pytest.approx(amount, abs=0.001)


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
    for name in ("tenant", "other", "nondep"):
        data["benunits"]["family" if name == "tenant" else name] = {
            "members": ["tenant", "son"] if name == "tenant" else [name],
            "benunit_rent": {2015: 0 if name == "nondep" else 7_800},
            "housing_benefit_applicable_income": {2015: 0},
            "would_claim_housing_benefit": {2015: name != "nondep"},
            "would_claim_uc": {2015: False},
        }
    # Reg 74(5) splits £14.55 a week between the joint tenants: £3.64 for tenant
    # A, with a quarter of the rent, and £7.28 for tenant B, with half.
    for name, deduction in (("family", 189.28), ("other", 378.56), ("nondep", 0)):
        data["benunits"][name]["housing_benefit_non_dep_deductions"] = {2015: deduction}
    # Four adults and one care room.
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


def test_protected_rent_counts_only_for_its_own_year():
    data = home(2)
    data["benunits"]["family"]["housing_benefit_protected_social_rent"] = {
        2026: 12_000,
        2028: 9_000,
    }
    expected = {2026: 12_000, 2027: 8_256, 2028: 9_000, 2029: 8_256}
    for years in (list(expected), list(expected)[::-1]):
        sim = Simulation(situation=data)
        for year in years:
            assert sim.calculate(HB, year)[0] == expected[year]


def tapered_home(person, year=2024, rooms=2, rent=8_000, children=0, **family):
    """A Housing Benefit claim by one adult of 45 in a council home."""
    data = home(rooms, year, age=45)
    data["households"]["home"]["rent"] = {year: rent}
    data["people"]["tenant"].update(
        {k: {year: v} for k, v in {"housing_benefit_reported": 1, **person}.items()}
    )
    unit = data["benunits"]["family"]
    del unit["housing_benefit_applicable_income"]
    unit["would_claim_uc"] = {year: False}
    unit.update({k: {year: v} for k, v in family.items()})
    for i in range(children):
        data["people"][f"child{i}"] = {"age": {year: 8}}
        unit["members"].append(f"child{i}")
        data["households"]["home"]["members"].append(f"child{i}")
    return data


def housing_benefit(data, year=2024):
    return Simulation(situation=data).calculate(HB, year)[0]


CHILD = dict(rooms=3, children=1)
WORK = dict(employment_income=12_000, hours_worked=20 * 52)
CREDITS = dict(
    employment_income=6_000,
    hours_worked=16 * 52,
    child_tax_credit_reported=1,
    working_tax_credit_reported=1,
)
ESA = dict(esa_contrib_reported=7_186.40)
PIP = dict(employment_income=10_000, hours_worked=10 * 52, pip_m_category="STANDARD")


@pytest.mark.parametrize(
    "person, facts, amount",
    [
        # The applicable amount is £90.50 x 52 = £4,706 without what is named.
        # Pay of £12,000 less £42.10 a week leaves £9,810.80. The rent less
        # 65% of £5,104.80. By law, with £83.24 for the child, £6,375.39.
        (WORK, CHILD, 4_681.88),
        # £8,000 - 65% x (£6,000 + £8,942.50 of tax credits - £2,189.20 - £4,706).
        (CREDITS, CHILD, 2_769.26),
        # The support component of £47.70 and the enhanced premium of £20.85
        # make the applicable amount £8,270.60, over the income of £7,186.40.
        # The rent of £6,000 is reduced by 14%.
        (ESA, dict(rent=6_000), 5_160),
    ],
    ids=["child", "child and tax credits", "ESA support component"],
)
def test_rent_unreduced_above_an_applicable_amount_that_is_too_low(
    person, facts, amount
):
    assert housing_benefit(tapered_home(person, **facts)) == pytest.approx(
        amount, abs=0.01
    )


@pytest.mark.parametrize(
    "income, amount",
    [
        (4_705, 6_880),
        (4_706, 6_880),
        (4_707, 8_000 - 0.65),
    ],
)
@pytest.mark.parametrize(
    "person, facts",
    [
        ({}, CHILD),
        ({"esa_includes_support_component": True}, {}),
    ],
    ids=["child", "ESA support component"],
)
def test_reduction_applies_up_to_the_applicable_amount(person, facts, income, amount):
    data = tapered_home(person, housing_benefit_applicable_income=income, **facts)
    assert housing_benefit(data) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("income", [4_705, 4_706, 4_707, 6_916])
@pytest.mark.parametrize(
    "award",
    [{"pip_m_category": "STANDARD"}, {"dla_m_category": "LOWER"}, {"is_blind": True}],
    ids=["PIP", "DLA", "blind"],
)
def test_reduction_applies_up_to_an_amount_with_the_disability_premium(award, income):
    # The premium makes the applicable amount (£90.50 + £42.50) x 52 = £6,916
    # (Sch 3 paras 12, 13 and 20(5)). £8,000 x 86% = £6,880.
    data = tapered_home(award, housing_benefit_applicable_income=income)
    assert housing_benefit(data) == pytest.approx(6_880, abs=0.01)


def test_reduction_applies_to_a_worker_on_pip():
    # The premium and £20 a week of disregarded pay: £8,000 x 86% - 65% x
    # (£10,000 - £1,040 - £6,916) = £5,551.40.
    assert housing_benefit(tapered_home(PIP)) == pytest.approx(5_551.40, abs=0.01)


@pytest.mark.parametrize(
    "person, facts, amount",
    [
        # £8,000 x 86% = £6,880, less 65% of £5,104.80: no child.
        ({}, dict(housing_benefit_applicable_income=9_810.80), 3_561.88),
        # £6,000 x 86% = £5,160, less 65% of £2,480.40: no ESA.
        (
            {},
            dict(rent=6_000, housing_benefit_applicable_income=7_186.40),
            3_547.74,
        ),
        # With the indicator, the £42.50 premium raises the applicable amount to
        # £6,916 and the earnings disregard to £1,040: £6,880 - 65% x £2,044.
        ({**PIP, "is_disabled_for_benefits": True}, {}, 5_551.40),
        # The council's own applicable amount, with £83.24 for the child:
        # £6,880 - 65% x (£9,810.80 - £9,034.48).
        (
            WORK,
            {**CHILD, "housing_benefit_applicable_amount": 9_034.48},
            6_375.39,
        ),
    ],
    ids=["no child", "no ESA", "disability indicator", "entered applicable amount"],
)
def test_reduction_applies_above_a_complete_applicable_amount(person, facts, amount):
    assert housing_benefit(tapered_home(person, **facts)) == pytest.approx(
        amount, abs=0.01
    )


@pytest.mark.parametrize(
    "year, esa, rent, kept, law",
    [
        # £102.15 a week against an allowance of £73.10: 65% of £1,510.60.
        (2015, 5_311.80, 6_000, 5_018.11, 5_160),
        (2018, 5_311.80, 6_000, 5_018.11, 5_160),
        # £126.45 a week against £90.50: 65% of £1,869.40.
        (2024, 6_575.40, 8_000, 6_784.89, 6_880),
    ],
)
def test_work_related_activity_component(year, esa, rent, kept, law):
    """An award from before 3 April 2017 keeps the component, which is the whole
    excess here. Main gives the kept amount. By law nothing tapers."""
    person = dict(esa_contrib_reported=esa, esa_includes_support_component=False)
    data = tapered_home(person, year, rent=rent)
    assert housing_benefit(data, year) == pytest.approx(kept, abs=0.01)
    data = tapered_home(person, year, rent=rent, housing_benefit_applicable_amount=esa)
    assert housing_benefit(data, year) == pytest.approx(law, abs=0.01)


def test_one_partners_indicator_already_gives_the_couple_their_premium():
    data = tapered_home(
        {"is_disabled_for_benefits": True, "is_claimant_or_partner": True},
        housing_benefit_applicable_income=12_000,
    )
    data["people"]["partner"] = {
        "age": {2024: 45},
        "is_claimant_or_partner": {2024: True},
        "pip_m_category": {2024: "STANDARD"},
    }
    data["benunits"]["family"]["members"].append("partner")
    data["households"]["home"]["members"].append("partner")
    # £6,880 less 65% of £12,000 - (£142.25 + £60.60) x 52 = £1,451.80.
    assert housing_benefit(data) == pytest.approx(5_936.33, abs=0.01)


WORK_RELATED = dict(esa_contrib_reported=4_706, esa_includes_support_component=False)
CARER = dict(
    carers_allowance_reported=4_258.80, employment_income=6_000, hours_worked=520
)


@pytest.mark.parametrize(
    "person, facts, year, kept, entry, law",
    [
        # £71.70 a week leaves £977.60 of the £4,706 ESA over. The law allows
        # £90.50, the whole ESA (Sch 3 paras 1(1)(a) and 1A).
        (
            {**WORK_RELATED, "age": 23},
            {},
            2024,
            7_364.56,
            dict(housing_benefit_has_main_phase_esa=True),
            6_880,
        ),
        # £4,706 + £5,200 - £260 is £4,940 over. The law disregards permitted
        # work up to £183.50 a week (Sch 4 para 10A).
        (
            {**WORK_RELATED, "employment_income": 5_200, "hours_worked": 416},
            {},
            2024,
            # Para 10A leaves only £4,706, so £8,000 × 86% is payable.
            6_880,
            dict(housing_benefit_permitted_work_disregard=5_200),
            6_880,
        ),
        # The same paragraph for credits without ESA. £9,000 - £260 is £4,034
        # over £4,706.
        (
            dict(employment_income=9_000, hours_worked=720),
            dict(housing_benefit_claimant_has_limited_capability_for_work=True),
            2024,
            5_377.90,
            dict(housing_benefit_permitted_work_disregard=9_000),
            6_880,
        ),
        # And for Severe Disablement Allowance. The £42.50 premium brings a £20
        # disregard: £5,881.20 + £5,200 - £1,040 is £3,125.20 over £6,916.
        (
            dict(
                sda_reported=5_881.20,
                employment_income=5_200,
                hours_worked=416,
                is_disabled_for_benefits=True,
            ),
            {},
            2024,
            # Para 10A leaves £5,881.20 below £6,916, so £8,000 × 86%.
            6_880,
            dict(housing_benefit_permitted_work_disregard=5_200),
            6_880,
        ),
        # Carer's Allowance of £4,258.80 + £6,000 - £260 is £2,921.60 over
        # £7,077.20. The law disregards £1,040 (Sch 4 para 5): £5,160 - 65% of
        # £2,141.60.
        (
            CARER,
            dict(rent=6_000),
            2024,
            4_100.96,
            dict(housing_benefit_special_earnings_disregard_eligible=True),
            3_767.96,
        ),
        # An entered income has the £1,040 off already.
        (
            CARER,
            dict(rent=6_000),
            2024,
            4_100.96,
            dict(housing_benefit_applicable_income=9_218.80),
            3_767.96,
        ),
    ],
    ids=[
        "under 25",
        "ESA and pay",
        "credits and pay",
        "SDA and pay",
        "carer",
        "entered income",
    ],
)
def test_rent_unreduced_until_the_missing_fact_is_entered(
    person, facts, year, kept, entry, law
):
    """Main gives the kept amount. The reduction alone would give £1,120 or
    £840 less, which is further from the law."""
    for entered, amount in (({}, kept), (entry, law)):
        data = tapered_home(person, year, **facts, **entered)
        assert housing_benefit(data, year) == pytest.approx(amount, abs=0.01)


def test_credits_only_couple_in_2016():
    data = tapered_home(
        {"is_claimant_or_partner": True},
        2016,
        housing_benefit_claimant_has_limited_capability_for_work=True,
    )
    data["people"]["partner"] = {
        "age": {2016: 45},
        "is_claimant_or_partner": {2016: True},
        "employment_income": {2016: 9_000},
        "hours_worked": {2016: 1_000},
    }
    family = data["benunits"]["family"]
    family["members"].append("partner")
    data["households"]["home"]["members"].append("partner")
    # As on main: £9,000 less £112.80 National Insurance and £520 is £2,395
    # over £114.85 x 52 = £5,972.20.
    assert housing_benefit(data, 2016) == pytest.approx(6_443.25, abs=0.01)
    # By law the work-related activity component adds £1,510.60 (Sch 3 paras
    # 21(2) and 23) and the disregard is £1,040 (Sch 4 para 3(2)):
    # £6,880 - 65% x £364.40.
    family["housing_benefit_applicable_amount"] = {2016: 7_482.80}
    family["housing_benefit_special_earnings_disregard_eligible"] = {2016: True}
    assert housing_benefit(data, 2016) == pytest.approx(6_643.14, abs=0.01)


def test_work_related_esa_and_a_partners_pay():
    amounts = {}
    disregard = dict(housing_benefit_special_earnings_disregard_eligible=True)
    allowance = dict(housing_benefit_applicable_amount=7_397)
    for name, entered in {
        "nothing": {},
        "disregard": disregard,
        "allowance": allowance,
        "both": {**disregard, **allowance},
    }.items():
        data = tapered_home(
            {**WORK_RELATED, "is_claimant_or_partner": True}, rent=4_000, **entered
        )
        data["people"]["partner"] = {
            "age": {2024: 45},
            "is_claimant_or_partner": {2024: True},
            "employment_income": {2024: 7_000},
            "hours_worked": {2024: 700},
        }
        data["benunits"]["family"]["members"].append("partner")
        data["households"]["home"]["members"].append("partner")
        amounts[name] = housing_benefit(data)
    # As on main: £4,706 + £7,000 - £520 is £3,789 over £142.25 x 52 = £7,397.
    assert amounts["nothing"] == pytest.approx(1_537.15, abs=0.01)
    assert amounts["allowance"] == pytest.approx(1_537.15, abs=0.01)
    # The law disregards £1,040 (Sch 4 para 3(2)). £90.50 a week holds no
    # component: £3,440 - 65% x £3,269, also with the allowance entered.
    assert amounts["disregard"] == pytest.approx(1_315.15, abs=0.01)
    assert amounts["both"] == pytest.approx(1_315.15, abs=0.01)


@pytest.mark.parametrize(
    "year, esa, amount",
    [
        # The premium isn't in the allowance (Sch 3 para 13(9)). £71.70 a week is
        # less than the £90.50 of the main phase, which the entries don't show,
        # so the rent stays whole: £8,000 - 65% x (£6,706 - £3,728.40).
        (2024, 4_706, 6_064.56),
        # £57.90 is less than £73.10 + £29.05, so the rent stays whole:
        # £8,000 - 65% x (£7,311.80 - £3,010.80).
        (2016, 5_311.80, 5_204.35),
    ],
)
def test_under_25_on_work_related_esa_with_a_premium_the_law_rules_out(
    year, esa, amount
):
    """By law £5,580 in both years, once the main phase is known."""
    data = tapered_home(
        {
            **WORK_RELATED,
            "age": 23,
            "esa_contrib_reported": esa,
            "private_pension_income": 2_000,
            "is_disabled_for_benefits": True,
        },
        year,
    )
    assert housing_benefit(data, year) == pytest.approx(amount, abs=0.01)


def test_component_does_not_go_with_the_premium():
    data = tapered_home(
        {
            "is_claimant_or_partner": True,
            "esa_contrib_reported": 5_311.80,
            "esa_includes_support_component": False,
            "is_disabled_for_benefits": True,
        },
        2015,
        housing_benefit_applicable_income=10_361.60,
    )
    data["people"]["partner"] = {
        "age": {2015: 45},
        "is_claimant_or_partner": {2015: True},
    }
    data["benunits"]["family"]["members"].append("partner")
    data["households"]["home"]["members"].append("partner")
    # The partner without ESA can claim, so the couple has the premium and no
    # component (Sch 3 para 22(1)): £6,880 - 65% x (£10,361.60 - £8,361.60).
    assert housing_benefit(data, 2015) == pytest.approx(5_580, abs=0.01)


def test_lone_parent_carer_already_has_the_larger_disregard():
    # £4,258.80 + £7,000 + £3,000, less £337.76 Income Tax and £1,300, is
    # £12,621.04. That is £1,215.36 over the entered (£90.50 + £45.60 +
    # £83.24) x 52 = £11,405.68: £5,160 - 65% x £1,215.36.
    data = tapered_home(
        {**CARER, "employment_income": 7_000, "private_pension_income": 3_000},
        rent=6_000,
        **CHILD,
        housing_benefit_applicable_amount=11_405.68,
    )
    assert housing_benefit(data) == pytest.approx(4_370.02, abs=0.01)


def test_applicable_amount_entered_for_one_home_of_two():
    person = dict(employment_income=10_000, hours_worked=900)
    data = tapered_home(person, housing_benefit_applicable_amount=4_706)
    second = tapered_home(person)
    for group, items in second.items():
        for name, facts in items.items():
            if "members" in facts:
                facts["members"] = ["second tenant"]
            data[group][f"second {name}"] = facts
    # £6,880 - 65% x (£9,740 - £4,706) for the first. The second's omitted
    # amount is worked out, and is the same.
    amounts = Simulation(situation=data).calculate(HB, 2024)
    np.testing.assert_allclose(amounts, [3_607.90, 3_607.90], atol=0.01)
    # So it is with the amount entered too.
    data["benunits"]["second family"]["housing_benefit_applicable_amount"] = {
        2024: 4_706
    }
    amounts = Simulation(situation=data).calculate(HB, 2024)
    np.testing.assert_allclose(amounts, [3_607.90, 3_607.90], atol=0.01)


def universal_credit(person, year=2024, rent=8_000, rooms=2, other=None):
    """The award of an adult of 45 in a council home, with one other member."""
    data = home(rooms, year, age=45)
    data["households"]["home"]["rent"] = {year: rent}
    unit = data["benunits"]["family"]
    del unit["housing_benefit_applicable_income"]
    unit["would_claim_uc"] = {year: True}
    data["people"]["tenant"].update({k: {year: v} for k, v in person.items()})
    if other:
        data["people"]["other"] = {k: {year: v} for k, v in other.items()}
        unit["members"].append("other")
        data["households"]["home"]["members"].append("other")
    return Simulation(situation=data).calculate("universal_credit", year)[0]


@pytest.mark.parametrize(
    "person, year, kept, entry, law",
    [
        # £4,721.40 + £8,000 - £7,186.40. By law £6,880 rent and £4,994.28
        # for limited capability for work-related activity.
        (ESA, 2024, 5_535, "uc_limited_capability_for_WRA", 9_409.28),
        # £3,813.84 + £8,000 - £5,311.80. By law £6,880 rent and £1,513.32 for
        # limited capability for work, an element that ended in April 2017.
        (
            {**WORK_RELATED, "esa_contrib_reported": 5_311.80},
            2016,
            6_502.04,
            "uc_limited_capability_for_work",
            6_895.36,
        ),
        # £4,721.40 + £8,000 - £4,706 - 55% of £5,200. By law £6,880 rent and
        # a work allowance of £4,848: 55% of £352.
        (
            {**WORK_RELATED, "employment_income": 5_200, "hours_worked": 416},
            2024,
            5_155.40,
            "uc_limited_capability_for_work",
            6_701.80,
        ),
    ],
    ids=["support group", "work-related group in 2016", "work-related group and pay"],
)
def test_uc_rent_unreduced_until_limited_capability_is_entered(
    person, year, kept, entry, law
):
    """Main gives the kept amount, and the reduction alone £1,120 less."""
    assert universal_credit(person, year) == pytest.approx(kept, abs=0.01)
    entered = {**person, entry: True}
    assert universal_credit(entered, year) == pytest.approx(law, abs=0.01)


def test_uc_rent_reduced_without_a_missing_amount():
    # Work-related ESA from after 3 April 2017 brings nothing more without pay,
    # once limited capability for work is entered: £4,721.40 + £6,880 - £4,706.
    entered = {**WORK_RELATED, "uc_limited_capability_for_work": True}
    assert universal_credit(entered) == pytest.approx(6_895.40, abs=0.01)
    # One element for the couple, through the partner:
    # £7,411.20 + £6,880 + £4,994.28 - £7,186.40.
    partner = {
        "age": 45,
        "is_claimant_or_partner": True,
        "uc_limited_capability_for_WRA": True,
    }
    couple = {**ESA, "is_claimant_or_partner": True}
    assert universal_credit(couple, other=partner) == pytest.approx(12_099.08, abs=0.01)


@pytest.mark.parametrize(
    "child, law",
    [
        ({"age": 8, "dla_sc_category": "MIDDLE"}, 18_979.56),
        # A first child born before 6 April 2017 brings £575.28 more.
        (
            {
                "age": 16,
                "is_qualifying_young_person_for_universal_credit": True,
                "pip_m_category": "STANDARD",
            },
            19_554.84,
        ),
    ],
    ids=["DLA", "PIP"],
)
def test_uc_rent_is_reduced_where_a_child_has_the_addition(child, law):
    """The rent is £9,600 less 14%, £8,256, and the child's award brings
    £1,977.48, with or without the disability input."""
    facts = dict(year=2026, rent=9_600, rooms=3)
    amount = universal_credit({}, other=child, **facts)
    assert amount == pytest.approx(law, abs=0.01)
    child = {**child, "is_disabled_for_benefits": True}
    amount = universal_credit({}, other=child, **facts)
    assert amount == pytest.approx(law, abs=0.01)


@pytest.mark.parametrize("rooms, rent", [(2, 9600), (3, 8256), (4, 7200)])
@pytest.mark.parametrize("entered", [None, False, True])
def test_esa_parent_with_disabled_child(rooms, rent, entered):
    # UC regs 22, 24, 36 and Sch 4 para 36. The child already gives the
    # work allowance. Ordinary LCW brings no extra element in 2026.
    parent = dict(
        age=35, esa_contrib_reported=4968.60, esa_includes_support_component=False
    )
    if entered is not None:
        parent["uc_limited_capability_for_work"] = entered
    child = dict(age=8, dla_sc_category="MIDDLE")
    amount = universal_credit(parent, 2026, 9600, rooms, child)
    expected = 12 * (424.90 + 303.94 + 164.79) + rent - 4968.60
    assert amount == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("year, support", [(2016, False), (2026, True), (2026, False)])
@pytest.mark.parametrize("reverse", [False, True])
def test_esa_parent_beside_another_tenant(year, support, reverse):
    data = home(3, year, age=35)
    data["people"]["tenant"].update(
        esa_contrib_reported={year: 7186.40 if support else 5311.80},
        esa_includes_support_component={year: support},
    )
    data["people"]["child"] = {"age": {year: 8}}
    members = ["child", "tenant"] if reverse else ["tenant", "child"]
    data["benunits"]["family"]["members"] = members
    data["households"]["home"]["members"] = members
    if reverse:
        data["people"] = dict(reversed(data["people"].items()))
    data["people"]["other"] = {"age": {year: 40}}
    data["benunits"]["other"] = {"members": ["other"]}
    data["households"]["other"] = dict(
        home(2, year)["households"]["home"], members=["other"]
    )
    # Preserve full rent for the missing pre-2017 LCW or support element.
    rent = 9600 if year == 2016 or support else 8256
    np.testing.assert_array_equal(
        Simulation(situation=data).calculate(UC, year), [rent, 8256]
    )
