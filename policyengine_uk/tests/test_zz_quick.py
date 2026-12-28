"""Throwaway: figures for the issue text."""
import pytest
from policyengine_uk import Simulation

Y = 2026


def test_print():
    out = []
    for declared in ((None, None), (True, None), (True, True)):
        for homes in (2, 1):
            facts = [{} if d is None else {"benunit_is_rent_liable": {Y: d}} for d in declared]
            base = {"would_claim_uc": {Y: True}, "would_claim_housing_benefit": {Y: False}, "would_claim_pc": {Y: False}}
            lodger = {} if homes == 2 else {"rent_paid_as_lodger": {Y: 1_500}}
            people = {
                "a": {"age": {Y: 42}, "is_household_head": {Y: True}},
                "b": {"age": {Y: 42}, "is_household_head": {Y: homes == 2}, **lodger},
            }
            home = {"tenure_type": {Y: "RENT_FROM_COUNCIL"}, "rent": {Y: 5_200}, "region": {Y: "LONDON"}, "brma": {Y: "INNER_SOUTH_EAST_LONDON"}}
            households = {"x": {"members": ["a"], **home}, "y": {"members": ["b"], **home}} if homes == 2 else {"x": {"members": ["a", "b"], **home}}
            sim = Simulation(situation={"people": people, "benunits": {"f": {"members": ["a"], **base, **facts[0]}, "g": {"members": ["b"], **base, **facts[1]}}, "households": households})
            out.append(f"QQ {declared} homes={homes} element={[round(float(v), 2) for v in sim.calculate('uc_housing_costs_element', Y)]}")
    owner = {"has_qualifying_site_or_mooring_liability": {Y: True}, "would_claim_uc": {Y: True}, "would_claim_housing_benefit": {Y: False}}
    sim = Simulation(situation={
        "people": {"a": {"age": {Y: 42}, "is_household_head": {Y: True}}, "b": {"age": {Y: 42}}, "c": {"age": {Y: 42}}},
        "benunits": {
            "f": {"members": ["a"], **owner, "benunit_rent": {Y: 0}},
            "g": {"members": ["b"], **owner, "benunit_rent": {Y: 5_200}},
            "h": {"members": ["c"], "would_claim_uc": {Y: False}, "benunit_rent": {Y: 0}},
        },
        "households": {"x": {"members": ["a", "b", "c"], "tenure_type": {Y: "OWNED_OUTRIGHT"}, "accommodation_type": {Y: "MOBILE"}, "rent": {Y: 5_200}, "region": {Y: "LONDON"}, "brma": {Y: "INNER_SOUTH_EAST_LONDON"}}},
    })
    out.append(f"QQ owner head pays 0, friend: {[round(float(v), 2) for v in sim.calculate('uc_housing_costs_element', Y)]}")
    pytest.fail("\n".join(out), pytrace=False)
