"""UC Schedule 4 paragraph 34 (NI) and paragraph 35 (GB)."""

import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.uc_social_rent import claims_fit_bill

YEAR = 2026


def shared_rents(
    country, ages, tenure="RENT_FROM_COUNCIL", others=1, *, rate=0, other_claims=True
):
    family = [f"member{i}" for i in range(len(ages))]
    tenants = [f"lodger{i}" for i in range(others)]
    # Each lodger is jointly liable to the landlord on the same bill.
    people = {
        name: {
            "age": {YEAR: age},
            "is_household_head": {YEAR: name == family[0]},
            "is_liable_for_household_rent": {
                YEAR: name == family[0] or name in tenants
            },
        }
        for name, age in zip(family + tenants, ages + [30] * others)
    }
    if not other_claims:
        for name, facts in people.items():
            facts["is_uc_claimant"] = {YEAR: name in family}
    sim = Simulation(
        reform={"gov.contrib.policyengine.economy.rent": {str(YEAR): rate}}
        if rate
        else None,
        situation={
            "people": people,
            "benunits": {
                "claim": {"members": family},
                **{name: {"members": [name]} for name in tenants},
            },
            "households": {
                "home": {
                    "members": family + tenants,
                    "country": {YEAR: country},
                    "tenure_type": {YEAR: tenure},
                    "rent": {YEAR: 12_000},
                }
            },
        },
    )
    rents = sim.calculate("uc_eligible_rent", YEAR).tolist()
    if tenure != "RENT_PRIVATELY":
        # Everyone outside the claim is a joint tenant, so no deduction.
        assert sim.calculate("uc_housing_costs_element", YEAR).tolist() == rents
    return rents


def test_couple_where_one_is_liable():
    # £12,000 plus £6,000 exceeds the bill, so each tenant gets half.
    assert shared_rents("NORTHERN_IRELAND", [40, 39]) == pytest.approx(
        [6_000, 6_000], abs=0.01
    )


@pytest.mark.parametrize("ages", [[40, 8, 6], [40, 39, 6]])
def test_three_listed_people_revert_to_equal_tenant_shares(ages):
    # £12,000 / 2 × 3 would exceed the bill.
    assert shared_rents("NORTHERN_IRELAND", ages) == pytest.approx(
        [6_000, 6_000], abs=0.01
    )


def test_housing_association_three_tenants_split_equally():
    # Two thirds plus two single thirds would exceed the bill.
    assert shared_rents(
        "NORTHERN_IRELAND", [40, 39], "RENT_FROM_HA", 2
    ) == pytest.approx([4_000, 4_000, 4_000], abs=0.01)


def test_single_person():
    assert shared_rents("NORTHERN_IRELAND", [40]) == [6_000, 6_000]


@pytest.mark.parametrize("ages", [[40, 39], [40, 8, 6], [40, 39, 6], [40]])
def test_england_counts_only_liable_listed_people(ages):
    assert shared_rents("ENGLAND", ages) == [6_000, 6_000]


def test_ni_private_rent_counts_only_liable_listed_people():
    assert shared_rents("NORTHERN_IRELAND", [40, 39], "RENT_PRIVATELY") == [
        6_000,
        6_000,
    ]


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_rent_increase_when_only_the_couple_claims():
    # Two listed people and two liable tenants. The couple gets the raised bill.
    assert shared_rents(
        "NORTHERN_IRELAND", [40, 39], rate=0.1, other_claims=False
    ) == pytest.approx([13_200, 0], abs=0.01)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_both_claims_split_the_raised_bill():
    # £13,200 + £6,600 would exceed £13,200, so split it equally.
    assert shared_rents("NORTHERN_IRELAND", [40, 39], rate=0.1) == pytest.approx(
        [6_600, 6_600], abs=0.01
    )


@pytest.mark.parametrize(
    "total, fits", [(11_999.99, True), (12_000, True), (12_000.01, False)]
)
def test_combined_claims_limit(total, fits):
    assert claims_fit_bill(total, 12_000) == fits


def test_couple_with_two_other_tenants_outside_the_claim():
    # Two listed people out of three liable tenants. No other claim uses the bill.
    assert shared_rents(
        "NORTHERN_IRELAND", [40, 39], others=2, other_claims=False
    ) == pytest.approx([8_000, 0, 0], abs=0.01)
