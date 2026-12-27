"""Throwaway: the benefit cap example, alone and sharing."""
import pytest
from policyengine_uk import Simulation


def test_look():
    out = []
    for shared in (True, False):
        P = {"a": {"age": {2021: 59}, "hours_worked": {2021: 2080}, "self_employment_income": {2021: 2000}}}
        B = {"a": {"members": ["a"], "would_claim_uc": {2021: True}}}
        members = ["a"]
        if shared:
            P = {"x": {"age": {2021: 27}, "hours_worked": {2021: 832}, "self_employment_income": {2021: 1}},
                 "y": {"age": {2021: 27}, "hours_worked": {2021: 2080}, "uc_limited_capability_for_WRA": {2021: True}}, **P}
            B = {"x": {"members": ["x", "y"], "would_claim_uc": {2021: True}}, **B}
            members = ["x", "y", "a"]
        sim = Simulation(situation={"people": P, "benunits": B, "households": {"h": {"members": members, "region": {2021: "LONDON"}, "local_authority": {2021: "WESTMINSTER"},
                                    "rent": {2021: 26000}, "council_tax": {2021: 2200}, "tenure_type": {2021: "RENT_PRIVATELY"}}}})
        out.append(f"~~shared {shared} " + " ".join(f"{x:.2f}" for x in sim.calculate("universal_credit", 2021)))
    pytest.fail("\n".join(out), pytrace=False)
