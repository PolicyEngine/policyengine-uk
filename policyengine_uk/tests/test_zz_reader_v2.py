"""Throwaway: does the deferral input stay in its own year, as the State Pension page says?"""
import pytest
from policyengine_uk import Simulation

def person(**p):
    return Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"], "claims_all_entitled_benefits": {2026: True, 2027: True}}}, "households": {"h": {"members": ["p"]}}})

def test_years():
    rows = []
    def show(tag, sim, years=(2025, 2026, 2027, 2028)):
        for y in years:
            rows.append(f"{tag} {y}: " + " ".join(f"{v}={float(sim.calculate(v, y)[0]):.2f}" for v in ("state_pension_weeks_deferred", "state_pension_reported", "state_pension_deferral_increase", "state_pension", "income_tax", "household_net_income")))
    full = 241.30 * 52; total = 13272.48 * 1.03
    show("weeks in 2026 only", person(age={2026: 68, 2027: 69, 2028: 70}, state_pension_reported={2026: full}, state_pension_weeks_deferred={2026: 52}))
    # The page: "For a later year, supply the total including the price-uprated increase and leave weeks at zero."
    show("page's advice, weeks left out of 2027", person(age={2026: 68, 2027: 69, 2028: 70}, state_pension_reported={2026: full, 2027: total}, state_pension_weeks_deferred={2026: 52}), (2026, 2027))
    show("same, weeks typed as 0 in 2027", person(age={2026: 68, 2027: 69, 2028: 70}, state_pension_reported={2026: full, 2027: total}, state_pension_weeks_deferred={2026: 52, 2027: 0}), (2026, 2027))
    # Small old pensions at 80 or over: the age addition, without any weeks.
    for w in (0, 52):
        for pw in (0.01, 0.2, 0.25, 0.3, 50): show(f"age 85 £{pw} weeks {w}", person(age={2026: 85}, state_pension_reported={2026: pw * 52}, state_pension_weeks_deferred={2026: w}), (2026,))
    pytest.fail("\n".join(["TABLE"] + rows))
