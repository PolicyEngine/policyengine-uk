"""An owner's site or mooring payment doesn't depend on a recorded tenancy, on
who heads the household or on which benefit each family claims."""

import itertools
import random

import numpy as np
import pytest
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.model_api import BenUnit, Variable
from policyengine_uk.utils.scenario import Scenario

YEAR = 2026
LONDON = {"country": "ENGLAND", "region": "LONDON", "brma": "INNER_SOUTH_EAST_LONDON"}
BELFAST = {
    "country": "NORTHERN_IRELAND",
    "region": "NORTHERN_IRELAND",
    "brma": "BELFAST",
}
GLASGOW = {"country": "SCOTLAND", "region": "SCOTLAND", "brma": "GREATER_GLASGOW"}
CARDIFF = {"country": "WALES", "region": "WALES", "brma": "CARDIFF"}
NATIONS = [LONDON, GLASGOW, CARDIFF, BELFAST]


def simulate(people, benunits, households):
    """Give every input for YEAR, since a plain value is for the default year."""

    def dated(entities):
        return {
            name: {
                key: value if key == "members" else {YEAR: value}
                for key, value in entity.items()
            }
            for name, entity in entities.items()
        }

    return Simulation(
        situation={
            "people": dated(people),
            "benunits": dated(benunits),
            "households": dated(households),
        }
    )


def owner_simulation(
    place, age, rent, tenancy=None, partner=False, child=False, friend=False
):
    """One owner family, with an adult non-dependant if ``friend``."""
    family = ["owner"] + ["partner"] * partner + ["child"] * child
    ages = {"owner": age, "partner": age, "child": 8, "friend": 30}
    people = {
        name: {
            "age": ages[name],
            "state_pension": 0,
            "is_household_head": name == "owner",
        }
        for name in family + ["friend"] * friend
    }
    if tenancy is not None:
        for person in people.values():
            person["is_liable_for_household_rent"] = tenancy
    pensioner = age >= 70
    benunits = {
        "family": {
            "members": family,
            "is_married": partner,
            "would_claim_uc": not pensioner,
            "would_claim_housing_benefit": pensioner,
            "has_qualifying_site_or_mooring_liability": True,
        }
    }
    if friend:
        benunits["friend"] = {
            "members": ["friend"],
            "would_claim_uc": False,
            "would_claim_housing_benefit": False,
        }
    home = {
        **place,
        "members": list(people),
        "tenure_type": "OWNED_OUTRIGHT",
        "accommodation_type": "MOBILE",
        "num_bedrooms": 2,
        "rent": rent,
    }
    return simulate(people, benunits, {"home": home})


@pytest.mark.parametrize("place", [LONDON, BELFAST], ids=["London", "Belfast"])
@pytest.mark.parametrize("age", [42, 72])
@pytest.mark.parametrize("partner", [False, True])
@pytest.mark.parametrize("child", [False, True])
@pytest.mark.parametrize("friend", [False, True])
def test_a_false_tenancy_leaves_an_owners_support_unchanged(
    place, age, partner, child, friend
):
    facts = dict(partner=partner, child=child, friend=friend)
    # An odd number of pence, so that a stored fraction would show.
    omitted = owner_simulation(place, age, 5_200.37, **facts)
    declared = owner_simulation(place, age, 5_200.37, tenancy=False, **facts)
    award = "housing_benefit" if age >= 70 else "uc_housing_costs_element"
    assert omitted.calculate(award, YEAR)[0] > 0
    for variable in (
        "uc_eligible_rent",
        "uc_non_dep_deductions",
        "uc_housing_costs_element",
        "universal_credit",
        "housing_benefit_eligible",
        "housing_benefit_eligible_rent",
        "housing_benefit_non_dep_deductions",
        "housing_benefit",
    ):
        np.testing.assert_array_equal(
            declared.calculate(variable, YEAR),
            omitted.calculate(variable, YEAR),
            err_msg=variable,
        )


@pytest.mark.parametrize("age", [42, 72])
@pytest.mark.parametrize("claimed", [(3, 3), (3, 1), (1, 3), (2, 1)])
@pytest.mark.parametrize("tenancy", [None, False, True])
def test_reports_of_one_site_bill_never_pay_more_than_the_bill(age, claimed, tenancy):
    bill = 5_200
    amounts = [bill * part / 3 for part in claimed]
    people = {
        name: {"age": age, "state_pension": 0, "is_household_head": name == "first"}
        for name in ("first", "second")
    }
    if tenancy is not None:
        for person in people.values():
            person["is_liable_for_household_rent"] = tenancy
    pensioner = age >= 70
    benunits = {
        f"{name}_family": {
            "members": [name],
            "would_claim_uc": not pensioner,
            "would_claim_housing_benefit": pensioner,
            "has_qualifying_site_or_mooring_liability": True,
            "benunit_rent": amount,
        }
        for name, amount in zip(people, amounts)
    }
    home = {
        **LONDON,
        "members": list(people),
        "tenure_type": "OWNED_OUTRIGHT",
        "accommodation_type": "MOBILE",
        "rent": bill,
    }
    sim = simulate(people, benunits, {"home": home})
    award = "housing_benefit" if pensioner else "uc_housing_costs_element"
    paid = sim.calculate(award, YEAR).sum()
    # The families' own amounts, up to the bill they share.
    np.testing.assert_allclose(paid, min(bill, sum(amounts)), atol=0.01)


def build(homes):
    """One simulation of many homes. Each home has a place, tenure, rent, the
    index of the household head and a list of families. A family has its
    members' ages, inputs for the family, and inputs for each member."""
    people, benunits, households = {}, {}, {}
    for h, home in enumerate(homes):
        members = []
        for f, family in home["families"]:
            names = [f"p{h}_{f}_{m}" for m in range(len(family["ages"]))]
            for name, age, facts in zip(
                names, family["ages"], family.get("people", [{}] * len(names))
            ):
                people[name] = {
                    "age": age,
                    "state_pension": 0,
                    "is_household_head": (f, name[-1]) == (home["head"], "0"),
                    **facts,
                }
            pensioner = family["ages"][0] >= 70
            benunits[f"b{h}_{f}"] = {
                "members": names,
                "is_married": len(names) == 2,
                "would_claim_uc": not pensioner,
                "would_claim_housing_benefit": pensioner,
                **family["facts"],
            }
            members += names
        households[f"h{h}"] = {
            **home["place"],
            "members": members,
            "tenure_type": home["tenure"],
            "accommodation_type": "MOBILE",
            "rent": home["rent"],
        }
    return simulate(people, benunits, households)


def support(homes):
    """Each home's support for the payment, by family, whatever their order."""
    sim = build(homes)
    # The housing element also has a value for a family that isn't on
    # Universal Credit. The working-age families here are all on it.
    on_universal_credit = sim.calculate("universal_credit", YEAR) > 0
    paid = sim.calculate("uc_housing_costs_element", YEAR).astype(float)
    paid = paid * on_universal_credit + sim.calculate("housing_benefit", YEAR)
    paid = iter(paid)
    return [{f: next(paid) for f, _ in home["families"]} for home in homes]


def drawn_homes(draw, count, supplied, tenure="OWNED_OUTRIGHT"):
    """Homes of one to three families, at least one with a site payment.

    ``supplied`` names the inputs given for everybody. The rest are left out
    for everybody, since a value for one family makes the others read false.
    """
    homes = []
    for number in range(count):
        rent = draw.choice([2_600, 2_600.39, 3_900.01])
        size = 1 + number % 3
        families = []
        for f in range(size):
            ages = [draw.choice([42, 72])] * draw.choice([1, 1, 2])
            facts = {
                "has_qualifying_site_or_mooring_liability": f == 0
                or draw.random() < 0.6,
                "uc_non_dep_deductions_renter_exempt": True,
                "housing_benefit_non_dep_deductions_claimant_exempt": True,
            }
            if "family liability" in supplied:
                facts["benunit_is_rent_liable"] = draw.random() < 0.7
            if "amount" in supplied:
                facts["benunit_rent"] = draw.choice(
                    [0, 700.13, rent / size, rent / 2, rent, rent]
                )
            family = {"ages": ages, "facts": facts}
            if "tenancy" in supplied:
                family["people"] = [
                    {"is_liable_for_household_rent": draw.random() < 0.5} for _ in ages
                ]
            families.append((f, family))
        homes.append(
            dict(
                place=NATIONS[number % 4],
                tenure=tenure,
                rent=rent,
                head=draw.randrange(size),
                families=families,
            )
        )
    return homes


def expected_support(home):
    """Work out who owes the payment and how much, family by family."""
    people, named, owing = {}, {}, set()
    for f, family in home["families"]:
        facts = family["facts"]
        liable = facts.get("benunit_is_rent_liable", facts.get("benunit_rent", 1) > 0)
        named[f] = sum(
            person["is_liable_for_household_rent"]
            for person in family.get("people", [])
        )
        if facts["has_qualifying_site_or_mooring_liability"] and liable:
            owing.add(f)
            people[f] = named[f] or len(family["ages"])
    for f, family in home["families"]:
        # A family without the fact owes the payment only if it is recorded.
        if f not in owing and family["facts"].get("benunit_is_rent_liable", True):
            people[f] = named[f] if owing else 0
        people.setdefault(f, 0)
    everyone = max(1, sum(people.values()))
    amounts = {
        f: family["facts"].get("benunit_rent", home["rent"] * people[f] / everyone)
        for f, family in home["families"]
    }
    sharing = [
        f
        for f, family in home["families"]
        if people[f] and family["facts"].get("benunit_is_rent_liable", True)
    ]
    sharing = [f for f in sharing if amounts[f] > 0]
    if round(100 * sum(amounts[f] for f in sharing)) > round(100 * home["rent"]):
        everyone = sum(people[f] for f in sharing)
        for f in sharing:
            amounts[f] = home["rent"] * people[f] / everyone
    return {f: amounts[f] if f in owing else 0 for f in people}


SUPPLIED = [
    set(names)
    for size in range(4)
    for names in itertools.combinations(("tenancy", "family liability", "amount"), size)
]


@pytest.mark.parametrize(
    "supplied", SUPPLIED, ids=lambda names: "+".join(sorted(names))
)
def test_each_owner_gets_their_own_part_of_the_bills(supplied):
    homes = drawn_homes(random.Random(2965), 240, supplied)
    paid = support(homes)
    assert sum(sum(home.values()) for home in paid) > 0
    for home, awards in zip(homes, paid):
        assert awards == pytest.approx(expected_support(home), abs=0.01), home
        assert sum(awards.values()) <= home["rent"] + 0.01, home


@pytest.mark.parametrize(
    "supplied",
    [names for names in SUPPLIED if "amount" in names],
    ids=lambda names: "+".join(sorted(names)),
)
def test_an_owner_who_also_lodges_gets_support_for_each_payment_once(supplied):
    homes = drawn_homes(random.Random(1986), 240, supplied)
    expected = [expected_support(home) for home in homes]
    lodgers = 0
    for home, awards in zip(homes, expected):
        for f, family in home["families"]:
            family["facts"]["qualifying_site_or_mooring_provider_is_social"] = True
            lodging = 1_000.50 * (f != home["head"] and awards[f] > 0)
            lodgers += lodging > 0
            people = family.setdefault("people", [{} for _ in family["ages"]])
            people[0]["rent_paid_as_lodger"] = lodging
            family["facts"]["benunit_rent"] += lodging
            awards[f] += lodging
    assert lodgers > 0
    for home, awards, paid in zip(homes, expected, support(homes)):
        assert paid == pytest.approx(awards, abs=0.01), home


@pytest.mark.parametrize(
    "supplied", SUPPLIED, ids=lambda names: "+".join(sorted(names))
)
def test_the_head_and_the_order_of_the_families_change_nothing(supplied):
    homes = drawn_homes(random.Random(2930), 120, supplied)
    moved = [
        {
            **home,
            "head": (home["head"] + 1) % len(home["families"]),
            "families": home["families"][::-1],
        }
        for home in homes
    ]
    for home, first, second in zip(homes, support(homes), support(moved)):
        assert first == pytest.approx(second, abs=0.01), home


RESULTS = (
    "share_of_household_rent",
    "benunit_rent",
    "uc_eligible_rent",
    "uc_non_dep_deductions",
    "uc_housing_costs_element",
    "universal_credit",
    "housing_benefit_eligible",
    "housing_benefit_eligible_rent",
    "housing_benefit_non_dep_deductions",
    "housing_benefit",
)


@pytest.mark.parametrize(
    "tenure", ["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA"]
)
@pytest.mark.parametrize(
    "supplied", SUPPLIED, ids=lambda names: "+".join(sorted(names))
)
def test_the_site_input_changes_nothing_in_a_rented_home(supplied, tenure):
    # A renter's payment for a site is rent, so the rules for rent decide.
    homes = drawn_homes(random.Random(12), 60, supplied, tenure=tenure)
    with_input = build(homes)
    for home in homes:
        for _, family in home["families"]:
            family["facts"]["has_qualifying_site_or_mooring_liability"] = False
    without = build(homes)
    for variable in RESULTS:
        np.testing.assert_array_equal(
            with_input.calculate(variable, YEAR),
            without.calculate(variable, YEAR),
            err_msg=variable,
        )


def two_families(ages, tenure="RENT_PRIVATELY", rent=5_200, place=LONDON, **facts):
    """Two single people, the first the head. Each fact is one value a family."""
    return dict(
        place=place,
        tenure=tenure,
        rent=rent,
        head=0,
        families=[
            (
                f,
                {
                    "ages": [age],
                    "facts": {
                        "would_claim_pc": False,
                        **{name: values[f] for name, values in facts.items()},
                    },
                },
            )
            for f, age in enumerate(ages)
        ],
    )


@pytest.mark.parametrize(
    "tenure, declared, paid",
    [
        ("OWNED_OUTRIGHT", False, 5_200),
        ("OWNED_OUTRIGHT", True, 5_200),
        ("RENT_PRIVATELY", True, 5_200),
        ("RENT_FROM_COUNCIL", True, 5_200),
        # The input isn't read in a rented home. Without a declaration, the
        # adult who pays no rent is the tenant's non-dependant: £20.40 x 52.
        ("RENT_PRIVATELY", False, 4_139.20),
        ("RENT_FROM_COUNCIL", False, 4_139.20),
    ],
)
def test_a_family_that_pays_nothing_adds_nothing_to_the_heads_bill(
    tenure, declared, paid
):
    # The head of 72 pays the whole £5,200. main gives the same to renters and
    # nothing to owners.
    facts = {"benunit_is_rent_liable": (True, True)} if declared else {}
    homes = [
        two_families(
            (72, 42),
            tenure=tenure,
            place=place,
            benunit_rent=(5_200, 0),
            has_qualifying_site_or_mooring_liability=(tenure == "OWNED_OUTRIGHT", True),
            **facts,
        )
        for place in NATIONS
    ]
    for awards in support(homes):
        assert awards == pytest.approx({0: paid, 1: 0}, abs=0.01)


@pytest.mark.parametrize("site", [False, True])
def test_an_owned_home_follows_which_family_is_declared_liable(site):
    # The second owner alone owes £5,200, and the head is their non-dependant:
    # 96.55 x 12 for Universal Credit, 20.40 x 52 for Housing Benefit. main
    # gives nothing.
    homes = [
        two_families(
            (42, age),
            tenure="OWNED_OUTRIGHT",
            place=place,
            benunit_is_rent_liable=(False, True),
            has_qualifying_site_or_mooring_liability=(site, True),
        )
        for place in NATIONS
        for age in (42, 72)
    ]
    for home, awards in zip(homes, support(homes)):
        pensioner = home["families"][1][1]["ages"] == [72]
        expected = 4_139.20 if pensioner else 4_041.40
        assert awards == pytest.approx({0: 0, 1: expected}, abs=0.01)


@pytest.mark.parametrize("tenure", ["RENT_PRIVATELY", "RENT_FROM_COUNCIL"])
@pytest.mark.parametrize("age", [42, 72])
def test_rent_is_not_lost_where_only_another_family_is_declared_liable(tenure, age):
    # In law the second family owes the £5,200. The model doesn't pass the
    # head's share to them, so the declaration is left out and the head keeps
    # the £5,200 that main gives. The rent still isn't paid twice.
    homes = [
        two_families(
            (age, age),
            tenure=tenure,
            place=place,
            benunit_is_rent_liable=(False, True),
            would_claim_uc=(age < 70, False),
            would_claim_housing_benefit=(age >= 70, False),
            uc_non_dep_deductions_renter_exempt=(True, True),
            housing_benefit_non_dep_deductions_claimant_exempt=(True, True),
        )
        for place in NATIONS
    ]
    for awards in support(homes):
        assert awards == pytest.approx({0: 5_200, 1: 0}, abs=0.01)
    # Where nobody is declared liable, nobody gets support. main gives £5,200.
    for home in homes:
        home["families"][1][1]["facts"]["benunit_is_rent_liable"] = False
    for awards in support(homes):
        assert awards == {0: 0, 1: 0}


def with_friends(home, ages=(42,)):
    """Add single adults who owe nothing and claim nothing."""
    for age in ages:
        f = len(home["families"])
        facts = dict(would_claim_uc=False, would_claim_housing_benefit=False)
        for name, values in (
            ("benunit_rent", 0),
            ("benunit_is_rent_liable", False),
        ):
            if any(name in family["facts"] for _, family in home["families"]):
                facts[name] = values
        home["families"].append((f, {"ages": [age], "facts": facts}))
    return home


# The weekly deduction is £20.40, £1,060.80 a year.
@pytest.mark.parametrize(
    "amounts, rent, awards",
    [
        # £13.60 and £6.80 a week.
        ((5_200, 2_600), 7_800, (4_492.80, 2_246.40)),
        ((2_600, 2_600), 5_200, (2_069.60, 2_069.60)),
        # An owner who pays nothing bears nothing.
        ((5_200, 0), 5_200, (4_139.20, 0)),
        ((0, 5_200), 5_200, (0, 4_139.20)),
        # One bill reported twice is divided equally, and so is the deduction.
        ((5_200, 5_200), 5_200, (2_069.60, 2_069.60)),
        # Without amounts, or without the bill.
        (None, 5_200, (2_069.60, 2_069.60)),
        ((5_200, 2_600), 0, (4_492.80, 2_246.40)),
        ((0, 0), 5_200, (0, 0)),
    ],
)
def test_owners_share_a_deduction_as_they_share_the_payment(amounts, rent, awards):
    # HB (SPC) Regs 2006 reg 55(5), HB Regs 2006 reg 74(5). main gives nothing.
    facts = {} if amounts is None else {"benunit_rent": amounts}
    homes = [
        with_friends(
            two_families(
                (72, 72),
                tenure="OWNED_OUTRIGHT",
                rent=rent,
                place=place,
                has_qualifying_site_or_mooring_liability=(True, True),
                **facts,
            )
        )
        for place in NATIONS
    ]
    for paid in support(homes):
        assert list(paid.values()) == pytest.approx([*awards, 0], abs=0.01)


@pytest.mark.parametrize("landlord", [(42,), (42, 42), (72, 72)])
@pytest.mark.parametrize("declared", [False, True])
@pytest.mark.parametrize("site", [500, 5_200])
def test_an_owners_landlord_is_not_their_non_dependant(landlord, declared, site):
    """The second family owes a site payment and pays the head £1,500 as a
    lodger. HB reg 3(2)(e)(ii)-(iii) and UC Sch 4 para 9(2)(e) leave out the
    person paid and their household. main gives the same amounts, all as rent
    from a private landlord."""
    homes = []
    for place, age, friends in itertools.product(NATIONS, (42, 72), (0, 1)):
        head = dict(
            would_claim_uc=False,
            would_claim_housing_benefit=False,
            would_claim_pc=False,
            benunit_rent=0,
        )
        owner = dict(
            would_claim_pc=False,
            has_qualifying_site_or_mooring_liability=True,
            qualifying_site_or_mooring_provider_is_social=True,
            benunit_rent=site + 1_500,
        )
        if declared:
            head["benunit_is_rent_liable"] = False
            owner["benunit_is_rent_liable"] = True
        lodger = {"rent_paid_as_lodger": 1_500}
        home = dict(
            place=place,
            tenure="OWNED_OUTRIGHT",
            rent=site,
            head=0,
            families=[
                (0, {"ages": list(landlord), "facts": head}),
                (1, {"ages": [age], "facts": owner, "people": [lodger]}),
            ],
        )
        homes.append(with_friends(home, ages=[42] * friends))
    for awards in support(homes):
        assert awards[1] == pytest.approx(site + 1_500, abs=0.01)
        assert sum(awards.values()) == awards[1]


@pytest.mark.parametrize(
    "terms",
    [
        {"householder_rent_agreement_type": "NON_COMMERCIAL"},
        {"householder_relationship": "CLOSE_RELATIVE"},
    ],
)
def test_lodging_that_is_not_commercial_leaves_the_deduction(terms):
    # Support covers the £5,200 for the site alone, and the head is the owner's
    # non-dependant: 96.55 x 12 and 20.40 x 52. main gives nothing.
    head = dict(would_claim_uc=False, would_claim_pc=False, benunit_rent=0)
    owner = dict(
        would_claim_pc=False,
        has_qualifying_site_or_mooring_liability=True,
        qualifying_site_or_mooring_provider_is_social=True,
        benunit_rent=6_700,
    )
    for age, expected in ((42, 4_041.40), (72, 4_139.20)):
        homes = [
            dict(
                place=place,
                tenure="OWNED_OUTRIGHT",
                rent=5_200,
                head=0,
                families=[
                    (0, {"ages": [42], "facts": head}),
                    (
                        1,
                        {
                            "ages": [age],
                            "facts": owner,
                            "people": [{"rent_paid_as_lodger": 1_500, **terms}],
                        },
                    ),
                ],
            )
            for place in NATIONS
        ]
        for awards in support(homes):
            assert awards == pytest.approx({0: 0, 1: expected}, abs=0.01)


def test_an_owner_who_does_not_lodge_bears_the_whole_deduction():
    # Two owners of 72 owe £2,600 each. The second also lodges with the head,
    # who owes nothing and is the first owner's non-dependant only: £2,600 -
    # £20.40 x 52. main gives the first nothing.
    owner = dict(would_claim_pc=False, has_qualifying_site_or_mooring_liability=True)
    head = dict(would_claim_uc=False, would_claim_pc=False, benunit_rent=0)
    homes = [
        dict(
            place=place,
            tenure="OWNED_OUTRIGHT",
            rent=5_200,
            head=0,
            families=[
                (0, {"ages": [42], "facts": head}),
                (1, {"ages": [72], "facts": {**owner, "benunit_rent": 2_600}}),
                (
                    2,
                    {
                        "ages": [72],
                        "facts": {**owner, "benunit_rent": 4_100},
                        "people": [{"rent_paid_as_lodger": 1_500}],
                    },
                ),
            ],
        )
        for place in NATIONS
    ]
    for awards in support(homes):
        assert awards == pytest.approx({0: 0, 1: 1_539.20, 2: 4_100}, abs=0.01)


def test_drawn_owners_and_non_dependants_never_get_more_than_the_bill():
    """Owners on either benefit, with zero, unequal and repeated amounts, and
    one or two adults who owe nothing. Housing Benefit owners bear their part
    of each deduction in proportion to the payment. One Universal Credit claim
    bears a whole contribution for each adult: the head's, or else the first."""
    draw = random.Random(74)
    homes = []
    for number in range(240):
        size = draw.choice([1, 2, 3])
        rent = draw.choice([5_200, 7_800, 9_100])
        home = dict(
            place=NATIONS[number % 4],
            tenure="OWNED_OUTRIGHT",
            rent=rent,
            head=draw.randrange(size),
            families=[
                (
                    f,
                    {
                        "ages": [draw.choice([42, 72])],
                        "facts": {
                            "would_claim_pc": False,
                            "has_qualifying_site_or_mooring_liability": True,
                            # So no Local Housing Allowance cap applies.
                            "qualifying_site_or_mooring_provider_is_social": True,
                            "benunit_rent": draw.choice([0, 1_300, rent / 2, rent]),
                        },
                    },
                )
                for f in range(size)
            ],
        )
        homes.append(with_friends(home, ages=[42] * draw.choice([1, 2])))
    for home, paid in zip(homes, support(homes)):
        owners = [
            f
            for f, family in home["families"]
            if "has_qualifying_site_or_mooring_liability" in family["facts"]
        ]
        friends = len(home["families"]) - len(owners)
        amounts = {f: home["families"][f][1]["facts"]["benunit_rent"] for f in owners}
        payers = [f for f in owners if amounts[f] > 0]
        if sum(amounts.values()) > home["rent"]:
            amounts = {
                f: home["rent"] / len(payers) if f in payers else 0 for f in owners
            }
        working = [f for f in owners if home["families"][f][1]["ages"] == [42]]
        first = home["head"] if home["head"] in working else (working or [None])[0]
        total = sum(amounts.values())
        for f in owners:
            if f in working:
                deduction = 1_158.60 * friends * (f == first)
            else:
                weekly = 20.40 * amounts[f] / total if total else 0
                deduction = int(weekly * 100 + 0.5) / 100 * 52 * friends
            expected = max(0, amounts[f] - deduction)
            assert paid[f] == pytest.approx(expected, abs=0.02), (home, paid)
        assert sum(paid.values()) <= home["rent"] + 0.01


# A year's contribution for one adult: 96.55 x 12 for Universal Credit (UC Regs
# 2013 Sch 4 para 14) and 20.40 x 52 for Housing Benefit (reg 74(1)(b)).
@pytest.mark.parametrize("age, contribution", [(42, 1_158.60), (72, 1_060.80)])
@pytest.mark.parametrize("friends", [1, 2])
def test_an_owner_bears_non_dependants_whoever_is_the_head(age, contribution, friends):
    def homes(supplied):
        for place, head, first in itertools.product(
            NATIONS, range(friends + 1), (0, 1)
        ):
            families = []
            for f in range(friends + 1):
                facts = {"has_qualifying_site_or_mooring_liability": f == 0}
                if f > 0:
                    facts["would_claim_uc"] = False
                if "amount" in supplied:
                    facts["benunit_rent"] = 5_200 * (f == 0)
                if "family liability" in supplied:
                    facts["benunit_is_rent_liable"] = f == 0
                family = {"ages": [30 if f else age], "facts": facts}
                if "tenancy" in supplied:
                    family["people"] = [{"is_liable_for_household_rent": False}]
                families.append((f, family))
            yield dict(
                place=place,
                tenure="OWNED_OUTRIGHT",
                rent=5_200,
                head=head,
                families=families[first:] + families[:first],
            )

    for supplied in SUPPLIED:
        for awards in support(list(homes(supplied))):
            assert awards[0] == pytest.approx(5_200 - friends * contribution, abs=0.01)
            assert sum(awards.values()) == awards[0]


@pytest.mark.parametrize("age, contribution", [(42, 1_158.60), (72, 1_060.80)])
@pytest.mark.parametrize("tenancy", [None, False])
@pytest.mark.parametrize("liable", [None, True, False])
def test_an_owner_who_pays_nothing_is_still_liable(age, contribution, tenancy, liable):
    """A liable owner who enters 0 is no non-dependant of the owner who pays,
    unless their family is supplied as not liable."""
    homes = []
    for place, head, first in itertools.product(NATIONS, (0, 1), (0, 1)):
        families = []
        for f, amount in enumerate((5_200, 0)):
            facts = {
                "has_qualifying_site_or_mooring_liability": True,
                "benunit_rent": amount,
                "would_claim_pc": False,
            }
            if liable is not None:
                facts["benunit_is_rent_liable"] = liable or f == 0
            family = {"ages": [age], "facts": facts}
            if tenancy is not None:
                family["people"] = [{"is_liable_for_household_rent": tenancy}]
            families.append((f, family))
        homes.append(
            dict(
                place=place,
                tenure="OWNED_OUTRIGHT",
                rent=5_200,
                head=head,
                families=families[first:] + families[:first],
            )
        )
    expected = 5_200 - contribution * (liable is False)
    for awards in support(homes):
        assert awards == pytest.approx({0: expected, 1: 0}, abs=0.01)


def test_a_site_payment_changes_nothing_in_other_homes():
    def renter(age, **facts):
        return {"ages": [age], "facts": facts}

    homes = [
        dict(place=place, tenure=tenure, rent=5_200.39, head=head, families=families)
        for place in NATIONS
        for tenure in ("RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT")
        for head in (0, 1)
        for families in (
            [(0, renter(42)), (1, renter(30, would_claim_uc=False))],
            [(0, renter(72)), (1, renter(42))],
            [
                (0, renter(42)),
                (1, renter(72, liable_for_share_of_household_rent=True)),
            ],
        )
    ]
    owner = dict(
        place=LONDON,
        tenure="OWNED_OUTRIGHT",
        rent=5_200,
        head=1,
        families=[
            (0, renter(42, has_qualifying_site_or_mooring_liability=True)),
            (1, renter(30, would_claim_uc=False)),
        ],
    )
    alone, beside = build(homes), build([*homes, owner])
    for variable in RESULTS:
        expected = alone.calculate(variable, YEAR)
        np.testing.assert_array_equal(
            beside.calculate(variable, YEAR)[: len(expected)],
            expected,
            err_msg=variable,
        )


def owner(year, place, site, **facts):
    """An owner of 42 who owes £5,200 to a social provider."""
    people = {"p": {"age": {year: 42}, "state_pension": {year: 0}}}
    family = {
        "would_claim_uc": True,
        "would_claim_housing_benefit": False,
        "would_claim_pc": False,
        "benunit_rent": 5_200,
        "has_qualifying_site_or_mooring_liability": site,
        "qualifying_site_or_mooring_provider_is_social": True,
    }
    home = {**place, "tenure_type": "OWNED_OUTRIGHT", "rent": 5_200, "num_bedrooms": 1}
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "b": {"members": ["p"], **{k: {year: v} for k, v in family.items()}}
            },
            "households": {
                "h": {"members": ["p"], **{k: {year: v} for k, v in home.items()}}
            },
        }
    )


@pytest.mark.parametrize(
    "place, year, element",
    [(BELFAST, year, 0) for year in (2015, 2016, 2017)]
    + [(BELFAST, 2018, 5_200)]
    + [(LONDON, year, 5_200) for year in (2015, 2016, 2017)],
)
def test_no_housing_costs_before_universal_credit_began(place, year, element):
    # The first claims in Northern Ireland opened on 27 September 2017
    # (SR 2017/190).
    paid, plain = (owner(year, place, site) for site in (True, False))
    assert paid.calculate("uc_housing_costs_element", year)[0] == pytest.approx(
        element, abs=0.01
    )
    more = paid.calculate("universal_credit", year) - plain.calculate(
        "universal_credit", year
    )
    assert more[0] == pytest.approx(element, abs=0.01)


def test_housing_costs_bring_the_lower_work_allowance():
    # A lone parent on £9,000. The site payment adds £1,158.60. The work
    # allowance falls from £710 to £427 a month (UC Regs 2013 reg. 22), so
    # 55% of £3,396 = £1,867.80 comes off: £709.20 less in all.
    def award(site):
        return Simulation(
            situation={
                "people": {
                    "parent": {"age": {YEAR: 42}, "employment_income": {YEAR: 9_000}},
                    "child": {"age": {YEAR: 9}},
                },
                "benunits": {
                    "family": {
                        "members": ["parent", "child"],
                        "would_claim_uc": {YEAR: True},
                        "would_claim_housing_benefit": {YEAR: False},
                        "would_claim_pc": {YEAR: False},
                        "benunit_rent": {YEAR: 1_158.60},
                        "has_qualifying_site_or_mooring_liability": {YEAR: site},
                    }
                },
                "households": {
                    "home": {
                        "members": ["parent", "child"],
                        "tenure_type": {YEAR: "OWNED_OUTRIGHT"},
                        "accommodation_type": {YEAR: "MOBILE"},
                        "rent": {YEAR: 1_158.60},
                        "num_bedrooms": {YEAR: 2},
                        **{key: {YEAR: value} for key, value in LONDON.items()},
                    }
                },
            }
        ).calculate("universal_credit", YEAR)[0]

    assert award(True) - award(False) == pytest.approx(-709.20, abs=0.01)


@pytest.mark.parametrize("liable", [False, True])
def test_a_reform_can_make_the_liability_permanent(liable):
    # Two council tenants in homes of their own. The first family's answer has
    # no date, so it isn't the year's and changes nothing. Building the homes
    # again must not stop.
    class benunit_is_rent_liable(Variable):
        value_type = bool
        entity = BenUnit
        label = "Liable for rent"
        definition_period = periods.ETERNITY

    def modify(simulation):
        simulation.tax_benefit_system.replace_variable(benunit_is_rent_liable)

    def homes(answer):
        people = {k: {"age": {YEAR: 42}, "state_pension": {YEAR: 0}} for k in "ab"}
        benunits = {
            f"family_{k}": {"members": [k], "would_claim_uc": {YEAR: True}}
            for k in "ab"
        }
        if answer is not None:
            benunits["family_a"]["benunit_is_rent_liable"] = {"ETERNITY": answer}
        place = {**LONDON, "tenure_type": "RENT_FROM_COUNCIL", "rent": 2_600}
        households = {
            f"home_{k}": {"members": [k], **{x: {YEAR: y} for x, y in place.items()}}
            for k in "ab"
        }
        return {"people": people, "benunits": benunits, "households": households}

    simulation = Simulation(
        situation=homes(None),
        scenario=Scenario(simulation_modifier=modify, applied_before_data_load=True),
    )
    simulation.build_from_situation(homes(liable))
    assert simulation.calculate("uc_housing_costs_element", YEAR) == pytest.approx(
        [2_600, 2_600], abs=0.01
    )
