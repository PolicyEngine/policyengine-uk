"""NI UC Schedule 4 paragraph 34 counts liabilities separately from claims."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "others, named, rate, expected",
    [
        (1, 1, 0, 12_000),
        (3, 1, 0, 6_600),
        (3, 3, 0, 6_600),
        (3, 1, -0.1, 5_940),
        (3, 3, -0.1, 5_940),
    ],
)
@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_declined_claim_on_shared_bill(reverse, others, named, rate, expected):
    year = 2026
    tenants = list("abc"[:others])
    members = ["head", "partner", *tenants]
    people = {
        name: {
            "age": {year: age},
            "is_household_head": {year: name == "head"},
            "is_liable_for_household_rent": {
                year: name == "head" or name in tenants[:named]
            },
        }
        for name, age in zip(members, [40, 39] + [30] * others)
    }
    families = {"couple": {"members": members[:2], "would_claim_uc": {year: True}}}
    for name in tenants:
        families[name] = {"members": [name], "would_claim_uc": {year: False}}
    if others == 3:
        for family in families.values():
            family["share_of_household_rent"] = {year: 0.25}
        for name in members:
            people[name]["is_uc_claimant"] = {year: name in members[:2]}
    if reverse:
        people = dict(reversed(people.items()))
        families = dict(reversed(families.items()))
    sim = Simulation(
        reform={"gov.contrib.policyengine.economy.rent": {str(year): rate}}
        if rate
        else None,
        situation={
            "people": people,
            "benunits": families,
            "households": {
                "home": {
                    "members": members,
                    "country": {year: "NORTHERN_IRELAND"},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 12_000 if others == 1 else 13_200},
                }
            },
        },
    )
    # A / B × C: divide the adjusted bill by two or four tenants,
    # then multiply by the two listed members of the couple.
    index = list(families).index("couple")
    assert sim.calculate("uc_eligible_rent", year)[index] == pytest.approx(
        expected, abs=0.01
    )


def test_separate_bills_and_claim_defaults():
    year = 2026
    people, families, homes = {}, {}, {}
    for key, country, tenure, claims in [
        ("declined", "NORTHERN_IRELAND", "RENT_FROM_COUNCIL", False),
        ("default", "NORTHERN_IRELAND", "RENT_FROM_COUNCIL", True),
        ("private", "NORTHERN_IRELAND", "RENT_PRIVATELY", False),
        ("gb", "ENGLAND", "RENT_FROM_COUNCIL", False),
    ]:
        members = [key + suffix for suffix in ("1", "2", "3")]
        for i, name in enumerate(members):
            people[name] = {
                "age": {year: [40, 39, 30][i]},
                "is_household_head": {year: i == 0},
                "is_liable_for_household_rent": {year: i != 1},
            }
        families[key] = {"members": members[:2]}
        families[key + "tenant"] = {
            "members": members[2:],
            "would_claim_uc": {year: claims},
            "would_claim_uc_at_legacy_closure": {year: True},
        }
        homes[key] = {
            "members": members,
            "country": {year: country},
            "tenure_type": {year: tenure},
            "rent": {year: 12_000},
        }
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    # Only the first couple has two listed people and no competing claim
    # under paragraph 34. Private rent and GB count only liable members.
    assert sim.calculate("uc_eligible_rent", year)[::2] == pytest.approx(
        [12_000, 6_000, 6_000, 6_000], abs=0.01
    )
    assert sim.calculate("uc_housing_costs_element", year)[0] == pytest.approx(
        12_000, abs=0.01
    )
