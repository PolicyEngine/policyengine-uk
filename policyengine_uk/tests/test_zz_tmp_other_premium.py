"""Throwaway: another home's entry for the shared premium, with nobody paying rent."""
import pytest
from policyengine_uk import Simulation

def sim(other):
    people = {n: {"age": {2025: 45}, "pip_dl_category": {2025: "STANDARD"}} for n in ("a", "b")}
    s = {"people": people, "benunits": {"f": {"members": ["a"]}, "g": {"members": ["b"]}}, "households": {"h": {"members": ["a", "b"]}}}
    if other:
        people["c"] = {"age": {2025: 50}}
        s["benunits"]["o"] = {"members": ["c"], "severe_disability_premium": {2025: 1000}}
        s["households"]["i"] = {"members": ["c"]}
    return Simulation(situation=s)

def test_fault():
    assert sim(False).calculate("severe_disability_premium", 2025)[0] == pytest.approx(4310.8, abs=0.01)
    assert sim(True).calculate("severe_disability_premium", 2025)[0] == 0
    assert sim(True).calculate("benefits_premiums", 2025)[0] == pytest.approx(sim(False).calculate("benefits_premiums", 2025)[0] - 4310.8, abs=0.01)
