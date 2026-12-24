"""Throwaway check: who claims, from reported awards, four families in one simulation."""

import numpy as np

from policyengine_uk import Simulation

YEAR = 2023
AWARDS = {
    "income_support_reported": {YEAR: 100},
    "child_tax_credit_reported": {YEAR: 100},
    "working_tax_credit_reported": {YEAR: 100},
}


def test_who_claims():
    people, units = {}, {}
    for unit in "abcd":
        claimant, other = unit + "1", unit + "2"
        people[claimant] = {"age": {YEAR: 45}, "is_claimant_or_partner": {YEAR: True}}
        people[other] = {"age": {YEAR: 30}, "is_claimant_or_partner": {YEAR: False}}
        units[unit] = {"members": [claimant, other]}
    people["b1"].update(AWARDS)
    people["c2"].update(AWARDS)
    for unit in "abcd":
        units[unit]["claims_all_entitled_benefits"] = {YEAR: unit == "d"}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": units,
            "households": {u: {"members": units[u]["members"]} for u in units},
        }
    )
    want = {
        "would_claim_IS": [False, True, False, True],
        "would_claim_CTC": [False, True, True, True],
        "would_claim_WTC": [False, True, True, True],
    }
    for name, expected in want.items():
        got = np.asarray(simulation.calculate(name, YEAR)).tolist()
        assert got == expected, (name, got)
