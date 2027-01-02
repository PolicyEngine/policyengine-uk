"""An owner's site or mooring payment beside two other rules for rent, the
reduction for spare bedrooms and the contributed change to rents, and the
penny on each side of the limits that tell its parts from other payments.

The amounts are worked out by hand from Universal Credit Regulations 2013
Schedule 4 paragraphs 14, 30 and 34 to 36, and Housing Benefit Regulations
2006 regulations A13(2) and 74. In 2026-27 a contribution is £96.55 a month in
Universal Credit (£1,158.60 a year) and the lowest Housing Benefit deduction is
£20.40 a week (£1,060.80 a year)."""

import pytest

from policyengine_uk import Simulation

YEAR = 2026
RENT_CHANGE = "gov.contrib.policyengine.economy.rent"
PLACES = {
    "ENGLAND": ("LONDON", "INNER_SOUTH_EAST_LONDON"),
    "SCOTLAND": ("SCOTLAND", "GREATER_GLASGOW"),
    "WALES": ("WALES", "CARDIFF"),
    "NORTHERN_IRELAND": ("NORTHERN_IRELAND", "BELFAST"),
}


def owner(age=42, **facts):
    """A family that owes a site payment, to a social provider unless given."""
    return {
        "ages": [age],
        "has_qualifying_site_or_mooring_liability": True,
        "qualifying_site_or_mooring_provider_is_social": True,
        "would_claim_uc": age < 70,
        "would_claim_housing_benefit": age >= 70,
        **facts,
    }


def friend(**facts):
    return {
        "ages": [42],
        "would_claim_uc": False,
        "would_claim_housing_benefit": False,
        **facts,
    }


def support(*families, country="ENGLAND", rent=5_200, bedrooms=None, change=None):
    """Each family's housing support. The first contains the household head."""
    people, benunits = {}, {}
    for f, family in enumerate(families):
        facts = dict(family)
        ages, lodging = facts.pop("ages"), facts.pop("people", None)
        names = [f"person_{f}_{m}" for m in range(len(ages))]
        for name, age, given in zip(names, ages, lodging or [{}] * len(ages)):
            people[name] = {
                "age": age,
                "state_pension": 0,
                "is_household_head": name == "person_0_0",
                **given,
            }
        benunits[f"family_{f}"] = {
            "members": names,
            "is_married": len(names) == 2,
            "would_claim_pc": False,
            **facts,
        }
    region, brma = PLACES[country]
    home = {
        "members": list(people),
        "country": country,
        "region": region,
        "brma": brma,
        "tenure_type": "OWNED_OUTRIGHT",
        "accommodation_type": "MOBILE",
        "rent": rent,
    }
    if bedrooms is not None:
        home["num_bedrooms"] = bedrooms

    def dated(entities):
        return {
            name: {
                key: value if key == "members" else {YEAR: value}
                for key, value in entity.items()
            }
            for name, entity in entities.items()
        }

    sim = Simulation(
        situation={
            "people": dated(people),
            "benunits": dated(benunits),
            "households": dated({"home": home}),
        },
        reform=None if change is None else {RENT_CHANGE: {str(YEAR): change}},
    )
    on_uc = sim.calculate("universal_credit", YEAR) > 0
    paid = sim.calculate("uc_housing_costs_element", YEAR) * on_uc
    return [float(x) for x in paid + sim.calculate("housing_benefit", YEAR)]


@pytest.mark.parametrize("country", PLACES)
@pytest.mark.parametrize(
    "bedrooms, paid",
    # £5,200 x 0.86 = £4,472 and £5,200 x 0.75 = £3,900. 0 is not reported.
    [(None, 5_200), (0, 5_200), (1, 5_200), (2, 4_472), (3, 3_900), (6, 3_900)],
)
def test_a_social_providers_payment_is_reduced_for_spare_bedrooms(
    country, bedrooms, paid
):
    # Northern Ireland makes the reduction good, as for a social tenant.
    if country == "NORTHERN_IRELAND":
        paid = 5_200
    assert support(owner(), country=country, bedrooms=bedrooms) == pytest.approx(
        [paid], abs=0.01
    )


def test_a_private_providers_payment_is_not_reduced():
    private = owner(qualifying_site_or_mooring_provider_is_social=False)
    assert support(private, bedrooms=3) == pytest.approx([5_200], abs=0.01)


@pytest.mark.parametrize("social", [False, True])
def test_housing_benefit_makes_no_reduction_for_a_site(social):
    # Reg A13(2)(c) leaves out mooring charges and payments for a site.
    pensioner = owner(72, qualifying_site_or_mooring_provider_is_social=social)
    assert support(pensioner, bedrooms=3) == pytest.approx([5_200], abs=0.01)


@pytest.mark.parametrize(
    "bedrooms, paid",
    # One room each for the owner and the head, who is their non-dependant:
    # £5,200, £4,472 or £3,900, less £1,158.60.
    [(2, 4_041.40), (3, 3_313.40), (4, 2_741.40)],
)
def test_an_owner_who_is_not_the_head_has_the_same_reduction(bedrooms, paid):
    # Nobody rents the home, so its head isn't a joint tenant of the owner.
    awards = support(friend(), owner(), bedrooms=bedrooms)
    assert awards == pytest.approx([0, paid], abs=0.01)


def test_two_owner_families_have_no_reduction():
    # Paragraph 36 reaches the listed persons' own bill only (paragraphs 34 and
    # 35(3)), not a bill that somebody else is liable for too (35(4) and (5)).
    first, second = owner(benunit_rent=5_200), owner(benunit_rent=2_600)
    awards = support(first, second, rent=7_800, bedrooms=6)
    assert awards == pytest.approx([5_200, 2_600], abs=0.01)


@pytest.mark.parametrize("age", [42, 72])
def test_the_contributed_change_raises_the_payment_once(age):
    # £5,200 x 1.1, whether or not the family's amount is entered.
    for facts in ({}, {"benunit_rent": 5_200}):
        assert support(owner(age, **facts), change=0.1) == pytest.approx(
            [5_720], abs=0.01
        )


@pytest.mark.parametrize(
    "amounts, rent, awards",
    [
        # Two bills. £20.40 a week is £13.60 and £6.80.
        # £5,720 - £707.20 and £2,860 - £353.60.
        ((5_200, 2_600), 7_800, [5_012.80, 2_506.40, 0]),
        # One bill reported twice: £2,860 each, less £10.20 x 52.
        ((5_200, 5_200), 5_200, [2_329.60, 2_329.60, 0]),
    ],
)
def test_the_contributed_change_leaves_the_division_as_it_was(amounts, rent, awards):
    owners = [owner(72, benunit_rent=amount) for amount in amounts]
    paid = support(*owners, friend(benunit_rent=0), rent=rent, change=0.1)
    assert paid == pytest.approx(awards, abs=0.01)


@pytest.mark.parametrize("ages", [(42, 42), (72, 72)])
@pytest.mark.parametrize(
    "last, awards",
    [
        # A third of £2,600.39 is £866.80 to the penny. Three of them pass the
        # bill by a penny and are still each family's part.
        (866.80, [866.80, 866.80, 866.80]),
        # Another penny isn't rounding, so the bill is divided by its four
        # payers: £2,600.39 / 4, and twice that for the couple.
        (866.81, [1_300.20, 650.10, 650.10]),
    ],
)
def test_parts_entered_to_the_penny_are_not_one_bill_entered_twice(ages, last, awards):
    age = ages[0]
    couple = {**owner(age, benunit_rent=866.80), "ages": list(ages)}
    others = [owner(age, benunit_rent=amount) for amount in (866.80, last)]
    paid = support(couple, *others, rent=2_600.39)
    assert paid == pytest.approx(awards, abs=0.01)


def relatives(lodging=(1_000.10, 1_000.20), **facts):
    """A couple who are close relatives of the head and pay them for lodging,
    with the site input. Only an amount above the lodging is a site payment."""
    return {
        **friend(has_qualifying_site_or_mooring_liability=True, **facts),
        "ages": [42, 42],
        "people": [
            {"rent_paid_as_lodger": paid, "householder_relationship": "CLOSE_RELATIVE"}
            for paid in lodging
        ],
    }


@pytest.mark.parametrize(
    "family_rent, paid",
    # £2,000.30 is the lodging alone, so the couple are non-dependants:
    # £5,200 - £1,060.80. A penny more is a site payment, so they owe it too.
    [(2_000.29, 4_139.20), (2_000.30, 4_139.20), (2_000.31, 5_200)],
)
def test_lodging_alone_is_no_site_payment_to_the_penny(family_rent, paid):
    head = owner(72, benunit_rent=5_200)
    awards = support(head, relatives(benunit_rent=family_rent), rent=5_200.01)
    assert awards[0] == pytest.approx(paid, abs=0.02)


def test_a_change_to_rents_does_not_turn_lodging_into_a_site_payment():
    # Each person's own rent is entered, and the couple's is all lodging.
    # £5,720 - £1,060.80.
    head = owner(72)
    head["people"] = [{"personal_rent": 5_200}]
    couple = relatives()
    for person in couple["people"]:
        person["personal_rent"] = person["rent_paid_as_lodger"]
    assert support(head, couple)[0] == pytest.approx(4_139.20, abs=0.01)
    assert support(head, couple, change=0.1)[0] == pytest.approx(4_659.20, abs=0.01)
