"""Throwaway: chosen homes for #3384. Always fails with a table."""
import numpy as np
import pytest

from policyengine_uk import Simulation


def run(cases, variables, title):
    """Each home in the order given and reversed."""
    rows = []
    for name, (year, region, unit, people) in cases.items():
        got = []
        for order in (list(people), list(people)[::-1]):
            sim = Simulation(situation={
                "people": {m: {k: {year: v} for k, v in people[m].items()} for m in order},
                "benunits": {"f": {"members": order, **{k: {year: v} for k, v in unit.items()}}},
                "households": {"h": {"members": order, "region": {year: region}}},
            })
            res = {}
            for v in variables:
                x = np.round(np.asarray(sim.calculate(v, year)).astype(float), 2)
                if sim.tax_benefit_system.variables[v].entity.key == "person":
                    res[v] = {m: q for m, q in sorted(zip(order, x.tolist())) if q}
                else:
                    res[v] = x.tolist()
            got.append(res)
        same = got[0] == got[1]
        rows.append(f"CASE {name} | orders agree {same} | {got[0]}" + ("" if same else f" || REV {got[1]}"))
    pytest.fail(title + "\n" + "\n".join(rows), pytrace=False)


A = "childcare_grant_assessed_dependants_income"
PARENT = {"age": 30, "is_claimant_or_partner": True, "is_parent": True, "current_education": "TERTIARY",
          "childcare_grant_full_time_student": True}


def students(first, second, heads=True):
    a, b = {**PARENT, **first}, {**PARENT, **second}
    kid = {"age": 4, "childcare_expenses": 30000, "is_claimant_or_partner": False}
    if heads:
        a["is_benunit_head"], b["is_benunit_head"], kid["is_benunit_head"] = False, True, False
    return (2026, "NORTH_WEST", {}, {"a": a, "b": b, "kid": kid})


def old(year=2026, region="NORTH_WEST", **both):
    p = {"age": 73, "is_claimant_or_partner": True, "state_pension_reported": 3000, **both}
    return (year, region, {"would_claim_pc": True}, {"a": {**p, "is_household_head": False}, "b": {**p, "is_household_head": True}})


CASES = {
    "two assessments 0 v 19000, b is head": students({A: 0}, {A: 19000}),
    "two assessments 18000 v 19000, b is head": students({A: 18000}, {A: 19000}),
    "a assessed 19000, b none": students({A: 19000}, {}),
    "a assessed 20107, b none": students({A: 20107}, {}),
    "a assessed 25000, b none": students({A: 25000}, {}),
    "a assessed 25000, elder; b none": students({A: 25000, "age": 31}, {}),
    "PC worked out by the model, b household head": old(),
    "PC worked out by the model, b household head, 2024": old(2024),
    "PC reported by both, b household head": old(pension_credit_reported=500),
    "Scotland PC worked out": old(region="SCOTLAND"),
}


def test_chosen():
    run(CASES, ["childcare_grant", "winter_fuel_payment", "pension_age_winter_heating_payment", "is_on_pension_credit",
                "pension_credit", "household_net_income"], "chosen 3384")
