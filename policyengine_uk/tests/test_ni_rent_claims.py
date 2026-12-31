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
        expected, abs=0.001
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
        [12_000, 6_000, 6_000, 6_000], abs=0.001
    )
    assert sim.calculate("uc_housing_costs_element", year)[0] == pytest.approx(
        12_000, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_tenants_from_family_shares(reverse):
    year = 2026
    people, families, homes = {}, {}, {}
    expected = {}
    # Schedule 4 para 34(4): bill / liable people × listed people.
    # A third for one known tenant implies two for twice that share.
    cases = [
        ([35], [32, 30], third, 2 * third, 12_000, 8_000.0000)
        for third in (1 / 3, 0.333, 0.3333333)
    ] + [
        # Model rule: two or four tenants fit. Keep the original bill test,
        # which gives half even with a child (9,900 + 6,600 > 13,200).
        ([38, 36], [33, 31], 0.5, 0.5, 13_200, 6_600.0000),
        ([38, 36], [33, 31, 7], 0.5, 0.5, 13_200, 6_600.0000),
        # Model rule: no count fits. Keep the original two assessed
        # adults out of three, £12,000 × 2 / 3.
        ([35], [32, 30], 0.4, 0.6, 12_000, 8_000.0000),
        ([35], [32, 30], 0.25, 0.75, 12_000, 8_000.0000),
        ([35], [32, 30], 0.3, 0.6, 12_000, 8_000.0000),
    ]
    for i, (first, second, a, b, bill, amount) in enumerate(cases):
        members = [f"h{i}p{j}" for j in range(len(first + second))]
        for j, (name, age) in enumerate(zip(members, first + second)):
            people[name] = {
                "age": {year: age},
                "is_household_head": {year: j == 0},
                "employment_income": {year: 6_000 if j == 0 and age == 35 else 0},
            }
        families[f"head{i}"] = {
            "members": members[: len(first)],
            "would_claim_uc": {year: False},
            "would_claim_uc_at_legacy_closure": {year: False},
            "share_of_household_rent": {year: a},
        }
        families[f"claim{i}"] = {
            "members": members[len(first) :],
            "would_claim_uc": {year: True},
            "share_of_household_rent": {year: b},
        }
        homes[f"home{i}"] = {
            "members": members,
            "country": {year: "NORTHERN_IRELAND"},
            "tenure_type": {year: "RENT_FROM_HA" if i % 2 else "RENT_FROM_COUNCIL"},
            "rent": {year: bill},
        }
        expected[f"claim{i}"] = amount
    if reverse:
        families = dict(reversed(families.items()))
    sim = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    rents = dict(zip(families, sim.calculate("uc_eligible_rent", year)))
    assert [rents[key] for key in expected] == pytest.approx(
        list(expected.values()), abs=0.001
    )
