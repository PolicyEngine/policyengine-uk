"""An owner's site or mooring payment doesn't depend on a recorded tenancy."""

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
    if tenancy:
        assert paid <= bill + 0.01
    else:
        # The families' own amounts, up to the bill they share.
        np.testing.assert_allclose(paid, min(bill, sum(amounts)), atol=0.01)
