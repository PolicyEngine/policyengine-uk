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
OLDER_ESA = dict(
    esa_income_reported=6_575.40,
    esa_includes_support_component=False,
    is_disabled_for_benefits=True,
)
PIP = dict(employment_income=10_000, hours_worked=10 * 52, pip_m_category="STANDARD")


@pytest.mark.parametrize(
    "person, facts, amount",
    [
        # The applicable amount is £90.50 x 52 = £4,706 in each home.
        # Nothing is missing here: £8,000 - 65% x (£12,000 - £260 - £4,706). By
        # law, £2,307.90.
        (WORK, {}, 3_427.90),
        # Pay of £12,000 less £42.10 a week leaves £9,810.80. The rent less
        # 65% of £5,104.80. By law, with £83.24 for the child, £6,375.39.
        (WORK, CHILD, 4_681.88),
        (CREDITS, CHILD, 2_774.13),
        # £6,000 - 65% x £2,480.40. By law, £5,160.
        (ESA, dict(rent=6_000), 4_387.74),
        # £8,000 - 65% x (£10,000 - £260 - £4,706). By law, £5,551.40.
        (PIP, {}, 4_727.90),
    ],
    ids=["pay", "child", "child and tax credits", "ESA support component", "PIP"],
)
def test_rent_unreduced_above_the_applicable_amount(person, facts, amount):
    """Main gives the same."""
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
        ({}, {}),
        ({}, CHILD),
        ({"esa_includes_support_component": True}, {}),
        ({"pip_m_category": "STANDARD"}, {}),
        ({"dla_m_category": "LOWER"}, {}),
        ({"is_blind": True}, {}),
    ],
    ids=["nothing", "child", "ESA support component", "PIP", "DLA", "blind"],
)
def test_reduction_applies_up_to_the_applicable_amount(person, facts, income, amount):
    data = tapered_home(person, housing_benefit_applicable_income=income, **facts)
    assert housing_benefit(data) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "income, amount",
    # The council's own applicable amount, with £83.24 for the child.
    [(9_034, 6_880), (9_034.48, 6_880), (9_035.48, 8_000 - 0.65)],
)
def test_reduction_applies_up_to_an_entered_applicable_amount(income, amount):
    data = tapered_home(
        {},
        **CHILD,
        housing_benefit_applicable_amount=9_034.48,
        housing_benefit_applicable_income=income,
    )
    assert housing_benefit(data) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "person, facts, amount",
    [
        # £6,000 less 65% of £2,480.40: no ESA. By law £3,547.74.
        (
            {},
            dict(rent=6_000, housing_benefit_applicable_income=7_186.40),
            4_387.74,
        ),
        # With the indicator, the £42.50 premium raises the applicable amount to
        # £6,916 and the earnings disregard to £1,040: £8,000 - 65% x £2,044.
        # By law £5,551.40.
        ({**PIP, "is_disabled_for_benefits": True}, {}, 6_671.40),
        # The council's own applicable amount, with £83.24 for the child:
        # £8,000 - 65% x (£9,810.80 - £9,034.48). By law £6,375.39.
        (
            WORK,
            {**CHILD, "housing_benefit_applicable_amount": 9_034.48},
            7_495.39,
        ),
    ],
    ids=["no ESA", "disability indicator", "entered applicable amount"],
)
def test_rent_unreduced_above_a_complete_applicable_amount(person, facts, amount):
    """The rule doesn't ask whether an amount is missing, or what is entered."""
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
    # £8,000 less 65% of £12,000 - (£142.25 + £60.60) x 52 = £1,451.80.
    assert housing_benefit(data) == pytest.approx(7_056.33, abs=0.01)


WORK_RELATED = dict(esa_contrib_reported=4_706, esa_includes_support_component=False)
WORKER = {**WORK_RELATED, "employment_income": 5_200, "hours_worked": 416}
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
            4_789,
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
            5_968.62,
            dict(housing_benefit_permitted_work_disregard=5_200),
            6_880,
        ),
        # A lone parent with credits: £5,200 + £7,000 - £1,300 is £1,865.52 over
        # the council's £9,034.48.
        (
            dict(
                employment_income=5_200, hours_worked=416, private_pension_income=7_000
            ),
            dict(
                **CHILD,
                housing_benefit_applicable_amount=9_034.48,
                housing_benefit_claimant_has_limited_capability_for_work=True,
            ),
            2024,
            6_787.41,
            dict(housing_benefit_permitted_work_disregard=5_200),
            6_880,
        ),
    ],
    ids=["under 25", "ESA and pay", "credits and pay", "SDA and pay", "lone parent"],
)
def test_entry_that_ends_the_taper_brings_the_reduction(
    person, facts, year, kept, entry, law
):
    """Main gives the kept amount. The reduction alone would give £1,120 less,
    which is further from the law."""
    for entered, amount in (({}, kept), (entry, law)):
        data = tapered_home(person, year, **facts, **entered)
        assert housing_benefit(data, year) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "entry",
    [
        {},
        dict(housing_benefit_special_earnings_disregard_eligible=True),
        # An entered income has the £1,040 off already.
        dict(housing_benefit_applicable_income=9_218.80),
    ],
    ids=["nothing", "disregard", "income"],
)
def test_carer_with_pay(entry):
    # Carer's Allowance of £4,258.80 + £6,000 - £260 is £2,921.60 over
    # £7,077.20. The law disregards £1,040 (Sch 4 para 5), which leaves
    # £2,141.60 to taper, so the rent stays whole. By law £3,767.96.
    data = tapered_home(CARER, rent=6_000, **entry)
    amount = 6_000 - 0.65 * (2_141.60 if entry else 2_921.60)
    assert housing_benefit(data) == pytest.approx(amount, abs=0.01)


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
    # 21(2) and 23) and the disregard is £1,040 (Sch 4 para 3(2)). £364.40 is
    # still over, so the rent stays whole: £8,000 - 65% x £364.40.
    family["housing_benefit_applicable_amount"] = {2016: 7_482.80}
    family["housing_benefit_special_earnings_disregard_eligible"] = {2016: True}
    assert housing_benefit(data, 2016) == pytest.approx(7_763.14, abs=0.01)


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
    # The law disregards £1,040 (Sch 4 para 3(2)), which leaves £3,269 over:
    # £4,000 - 65% x £3,269, as on main with this entry.
    assert amounts["disregard"] == pytest.approx(1_875.15, abs=0.01)
    assert amounts["allowance"] == pytest.approx(1_537.15, abs=0.01)
    # The same with both. By law £3,440 - 65% x £3,269 = £1,315.15 for an award
    # without the component.
    assert amounts["both"] == pytest.approx(1_875.15, abs=0.01)


@pytest.mark.parametrize(
    "year, esa, amount",
    [
        # £71.70 + £42.50 a week is less than the £90.50 + £35.95 of an award
        # from before 3 April 2017. The rent stays whole:
        # £8,000 - 65% x (£6,706 - £5,938.40). By law £5,580 for this award.
        (2024, 4_706, 7_501.06),
        # £57.90 + £32.25 is less than £73.10 + £29.05. The rent stays whole:
        # £8,000 - 65% x (£7,311.80 - £4,687.80). By law £5,580.
        (2016, 5_311.80, 6_294.40),
    ],
)
def test_under_25_on_work_related_esa_with_a_premium_the_law_rules_out(
    year, esa, amount
):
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
    # component (Sch 3 para 22(1)): £8,000 - 65% x (£10,361.60 - £8,361.60).
    # By law £5,580.
    assert housing_benefit(data, 2015) == pytest.approx(6_700, abs=0.01)


def test_lone_parent_carer_already_has_the_larger_disregard():
    # £4,258.80 + £7,000 + £3,000, less £337.76 Income Tax and £1,300, is
    # £12,621.04. That is £1,215.36 over the entered (£90.50 + £45.60 +
    # £83.24) x 52 = £11,405.68: £6,000 - 65% x £1,215.36. By law £4,370.02.
    data = tapered_home(
        {**CARER, "employment_income": 7_000, "private_pension_income": 3_000},
        rent=6_000,
        **CHILD,
        housing_benefit_applicable_amount=11_405.68,
    )
    assert housing_benefit(data) == pytest.approx(5_210.02, abs=0.01)


def test_applicable_amount_entered_for_one_home_of_two():
    person = dict(employment_income=10_000, hours_worked=900)
    data = tapered_home(person, housing_benefit_applicable_amount=4_706)
    second = tapered_home(person)
    for group, items in second.items():
        for name, facts in items.items():
            if "members" in facts:
                facts["members"] = ["second tenant"]
            data[group][f"second {name}"] = facts
    # £8,000 - 65% x (£9,740 - £4,706) for the first. The second's omitted
    # amount becomes 0 (#3350): £8,000 - 65% x £9,740. Both as on main.
    amounts = Simulation(situation=data).calculate(HB, 2024)
    np.testing.assert_allclose(amounts, [4_727.90, 1_669], atol=0.01)
    # By law £3,607.90 each.
    data["benunits"]["second family"]["housing_benefit_applicable_amount"] = {
        2024: 4_706
    }
    amounts = Simulation(situation=data).calculate(HB, 2024)
    np.testing.assert_allclose(amounts, [4_727.90, 4_727.90], atol=0.01)


@pytest.mark.parametrize(
    "award, amount",
    [
        # The law deducts £19.30 a week from £6,880, unless the ESA is in its
        # assessment phase (reg 74(8)(a)). So the rent stays whole.
        (dict(esa_income_reported=3_728.40), 8_000 - 1_003.60),
        # Contributory ESA alone always brings the deduction.
        (dict(esa_contrib_reported=3_728.40), 6_880 - 1_003.60),
        ({}, 6_880 - 1_003.60),
    ],
    ids=["income-related ESA", "contributory ESA", "no award"],
)
def test_young_non_dependant_on_esa(award, amount):
    data = home_with_young_non_dependant(award)
    assert housing_benefit(data) == pytest.approx(amount, abs=0.01)


def home_with_young_non_dependant(award, year=2024):
    data = tapered_home({"is_household_head": True}, year, rooms=3)
    young = {"age": 23, "esa_includes_support_component": False, **award}
    data["people"]["young"] = {k: {year: v} for k, v in young.items()}
    data["benunits"]["young"] = {"members": ["young"], "would_claim_uc": {year: False}}
    data["households"]["home"]["members"].append("young")
    return data


@pytest.mark.parametrize(
    "award", ["esa_income_reported", "income_support_reported", "jsa_income_reported"]
)
def test_young_non_dependant_with_an_award_that_has_closed(award):
    # These awards end in 2026, so the model deducts in 2028. By law the
    # Universal Credit that follows them brings no deduction without earnings
    # (reg 74(8)(b)). The rent stays whole: 14% of £8,000 more.
    kept, reduced = (
        housing_benefit(home_with_young_non_dependant(facts, 2028), 2028)
        for facts in ({award: 3_728.40}, {})
    )
    assert reduced < 6_880
    assert kept - reduced == pytest.approx(1_120, abs=0.01)


@pytest.mark.parametrize(
    "rents, entered, amounts",
    [
        # £19.30 a week for the non-dependant, half from each: £501.80.
        ((6_000, 6_000), "benunit_rent", (5_160 - 501.80, 5_160 - 501.80)),
        # The law takes £4.83 and £14.48 a week (reg 74(5)), but the model halves
        # it, so the rent stays whole. The reduction would give the first
        # £2,078.20, further from the law's £2,328.84 than main's £2,498.20.
        ((3_000, 9_000), "benunit_rent", (3_000 - 501.80, 9_000 - 501.80)),
        ((3_000, 9_000), "personal_rent", (2_580 - 251.16, 7_740 - 752.96)),
    ],
    ids=["equal rents", "unequal family rents", "unequal personal rents"],
)
def test_joint_tenants_share_a_deduction(rents, entered, amounts):
    data = tapered_home({"is_household_head": True}, rooms=4, rent=12_000)
    data["people"]["second"] = {
        "age": {2024: 45},
        "housing_benefit_reported": {2024: 1},
    }
    data["people"]["nondep"] = {"age": {2024: 30}}
    unit = {"would_claim_uc": {2024: False}}
    data["benunits"]["second"] = {**unit, "members": ["second"]}
    data["benunits"]["nondep"] = {**unit, "members": ["nondep"]}
    data["households"]["home"]["members"] += ["second", "nondep"]
    for name, family, rent in (
        ("tenant", "family", rents[0]),
        ("second", "second", rents[1]),
        ("nondep", "nondep", 0),
    ):
        data["people"][name]["is_liable_for_household_rent"] = {2024: rent > 0}
        personal = entered == "personal_rent"
        payer = data["people"][name] if personal else data["benunits"][family]
        payer[entered] = {2024: rent}
    awards = Simulation(situation=data).calculate(HB, 2024)
    np.testing.assert_allclose(awards[:2], amounts, atol=0.01)


def test_protected_rent_counts_above_the_applicable_amount():
    # 65% of £1,000 comes off the protected £9,000, or off the current £8,000,
    # not off the protected £7,000.
    for protected, rent in ((9_000, 9_000), (7_000, 8_000)):
        data = tapered_home(
            {},
            housing_benefit_applicable_income=5_706,
            housing_benefit_protected_social_rent=protected,
        )
        assert housing_benefit(data) == pytest.approx(rent - 650, abs=0.01)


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
    "person, year, amount",
    [
        # £4,721.40 + £8,000 - £7,186.40. By law £6,880 rent and £4,994.28
        # for limited capability for work-related activity: £9,409.28.
        (ESA, 2024, 5_535),
        # £4,721.40 + £8,000. The claim ends income-related ESA. By law £6,880
        # rent and, for an award from before 3 April 2017, £1,873.32 for limited
        # capability for work: £13,474.72.
        (OLDER_ESA, 2024, 12_721.40),
        ({**OLDER_ESA, "uc_limited_capability_for_work": True}, 2024, 12_721.40),
        # £3,813.84 + £8,000 - £5,311.80. By law £6,880 rent and £1,513.32 for
        # limited capability for work: £6,895.36.
        ({**WORK_RELATED, "esa_contrib_reported": 5_311.80}, 2016, 6_502.04),
        # £4,721.40 + £8,000 - £4,706 - 55% of £5,200. By law £6,880 rent and
        # a work allowance of £4,848: £6,701.80.
        (WORKER, 2024, 5_155.40),
        # The allowance, once entered, leaves 55% of £352.
        ({**WORKER, "uc_limited_capability_for_work": True}, 2024, 7_821.80),
        # An older award can still lack its element, so the rent stays whole:
        # £4,721.40 + £8,000 - £4,706. By law £6,895.40 for a later award.
        ({**WORK_RELATED, "uc_limited_capability_for_work": True}, 2024, 8_015.40),
        # National Insurance credits only. By law £11,601.40 for a later claim.
        ({"uc_limited_capability_for_work": True}, 2024, 12_721.40),
        ({"incapacity_benefit_reported": 1_000}, 2024, 11_721.40),
        # £4,721.40 + £8,000 + £4,994.28 - 55% of £5,200. Without limited
        # capability for work there is no work allowance. By law £6,880 rent and
        # 55% of £352: £16,402.08.
        (
            {
                "is_disabled_for_benefits": True,
                "uc_limited_capability_for_work": False,
                "employment_income": 5_200,
                "hours_worked": 416,
            },
            2024,
            14_855.68,
        ),
    ],
    ids=[
        "support group",
        "older income-related ESA",
        "older ESA and limited capability",
        "work-related group in 2016",
        "work-related group and pay",
        "pay and limited capability",
        "work-related group and limited capability",
        "limited capability",
        "Incapacity Benefit",
        "element without the work allowance",
    ],
)
def test_uc_rent_unreduced_without_the_health_element(person, year, amount):
    """Main gives the same."""
    assert universal_credit(person, year) == pytest.approx(amount, abs=0.01)


def test_uc_rent_unreduced_without_a_bedroom_count():
    # £4,721.40 + £8,000. An entitlement entered for another family makes this
    # one's 0 (#3350).
    data = home(2, 2024, age=45)
    data["households"]["home"]["rent"] = {2024: 8_000}
    unit = data["benunits"]["family"]
    del unit["housing_benefit_applicable_income"]
    unit["would_claim_uc"] = {2024: True}
    for allowed, amount in ((0, 12_721.40), (1, 11_601.40)):
        unit["LHA_allowed_bedrooms"] = {2024: allowed}
        award = Simulation(situation=data).calculate("universal_credit", 2024)[0]
        assert award == pytest.approx(amount, abs=0.01)


def test_uc_rent_reduced_with_the_health_element():
    # £4,721.40 + £6,880 + £4,994.28 - £7,186.40.
    entered = {**ESA, "uc_limited_capability_for_WRA": True}
    assert universal_credit(entered) == pytest.approx(9_409.28, abs=0.01)
    # Nothing is missing without an award: £4,721.40 + £6,880.
    assert universal_credit({}) == pytest.approx(11_601.40, abs=0.01)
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
    "award, amount",
    [
        # £7,411.20 + £8,000 on main. By law £6,880 rent and £4,994.28 for the
        # older partner (Sch 9 para 5): £19,285.48.
        (dict(aa_category="HIGHER"), 15_411.20),
        (dict(pip_m_category="STANDARD"), 15_411.20),
        ({}, 14_291.20),
        (dict(aa_category="HIGHER", uc_limited_capability_for_WRA=True), 19_285.48),
    ],
    ids=["Attendance Allowance", "PIP", "no award", "element entered"],
)
def test_uc_mixed_age_couple(award, amount):
    older = {"age": 70, "is_claimant_or_partner": True, **award}
    person = {"age": 60, "is_claimant_or_partner": True}
    assert universal_credit(person, other=older) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "facts, amount",
    [
        # £4,721.40 + £8,000. By law £6,880 rent and £2,379.72 for caring.
        (
            dict(carers_allowance_reported=1, would_claim_carers_allowance=False),
            12_721.40,
        ),
        (dict(care_hours=35, would_claim_carers_allowance=False), 13_981.12),
        (dict(care_hours=20), 11_601.40),
        # A carer can have the health element only: £6,880 + £4,994.28.
        (
            dict(
                care_hours=35,
                would_claim_carers_allowance=False,
                uc_limited_capability_for_WRA=True,
            ),
            16_595.68,
        ),
    ],
    ids=["no carer element", "carer element", "too few hours", "health element"],
)
def test_uc_carer(facts, amount):
    assert universal_credit(facts) == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "child, kept, law",
    [
        ({"age": 8, "dla_sc_category": "MIDDLE"}, 18_346.08, 18_979.56),
        # A first child born before 6 April 2017 brings £575.28 more.
        (
            {
                "age": 16,
                "is_qualifying_young_person_for_universal_credit": True,
                "pip_m_category": "STANDARD",
            },
            18_921.36,
            19_554.84,
        ),
    ],
    ids=["DLA", "PIP"],
)
def test_uc_rent_unreduced_until_a_child_has_the_addition(child, kept, law):
    """Main gives the kept amount, and the reduction alone £1,344 less. By law
    the rent is £8,256 and the disabled child brings £1,977.48."""
    facts = dict(year=2026, rent=9_600, rooms=3)
    amount = universal_credit({}, other=child, **facts)
    assert amount == pytest.approx(kept, abs=0.01)
    child = {**child, "is_disabled_for_benefits": True}
    amount = universal_credit({}, other=child, **facts)
    assert amount == pytest.approx(law, abs=0.01)
