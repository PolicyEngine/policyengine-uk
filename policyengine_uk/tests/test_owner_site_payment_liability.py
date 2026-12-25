"""An owner's site or mooring payment doesn't depend on a recorded tenancy, on
who heads the household or on which benefit each family claims."""

import itertools
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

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


@pytest.mark.parametrize(
    "supplied", SUPPLIED, ids=lambda names: "+".join(sorted(names))
)
def test_a_rented_home_with_a_site_payment_never_gets_more_than_its_rent(supplied):
    homes = drawn_homes(random.Random(12), 120, supplied, tenure="RENT_FROM_COUNCIL")
    for home, awards in zip(homes, support(homes)):
        owes_site = expected_support(home)
        if any(owes_site.values()):
            assert sum(awards.values()) <= home["rent"] + 0.01, home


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
    for variable in (
        "share_of_household_rent",
        "benunit_rent",
        "uc_eligible_rent",
        "uc_non_dep_deductions",
        "universal_credit",
        "housing_benefit_eligible_rent",
        "housing_benefit_non_dep_deductions",
        "housing_benefit",
    ):
        expected = alone.calculate(variable, YEAR)
        np.testing.assert_array_equal(
            beside.calculate(variable, YEAR)[: len(expected)],
            expected,
            err_msg=variable,
        )
