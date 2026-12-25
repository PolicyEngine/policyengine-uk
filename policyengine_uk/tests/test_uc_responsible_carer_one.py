"""Prints one made-up family's Universal Credit, and fails on purpose."""

import pytest

from policyengine_uk import Simulation

VARIABLES = [
    "uc_is_responsible_carer",
    "uc_mif_applies",
    "uc_individual_earned_income",
    "universal_credit",
    "household_net_income",
]


def test_print():
    trader = {"age": 35, "self_employment_income": 6_000, "is_parent": True}
    for flag in (
        "uc_is_adopter_in_first_year",
        "uc_is_foster_parent_or_new_friend_or_family_carer",
    ):
        for order in (["flagged", "other", "child"], ["other", "flagged", "child"]):
            facts = {
                "flagged": {**trader, "is_claimant_or_partner": True, flag: True},
                "other": {**trader, "is_claimant_or_partner": True},
                "child": {"age": 1, "is_claimant_or_partner": False},
            }
            simulation = Simulation(
                situation={
                    "people": {
                        name: {k: {2026: v} for k, v in facts[name].items()}
                        for name in order
                    },
                    "benunits": {"family": {"members": order}},
                    "households": {
                        "home": {"members": order, "region": {2026: "NORTH_WEST"}}
                    },
                }
            )
            print(flag, order[0])
            for name in VARIABLES:
                print("   ", name, simulation.calculate(name, 2026).tolist())
    pytest.fail("printed on purpose", pytrace=False)
