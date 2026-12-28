"""Throwaway: a few made-up homes, printed."""

import pytest

from policyengine_uk import Simulation

S = {"is_in_non_advanced_education": True}
P = {"is_parent": True}
F = {"is_claimant_or_partner": False}
NO = {"current_education": "NOT_IN_EDUCATION"}
CASES = {
    "p1a": [(55_000, 45, {}), (10_000, 18, S)],
    "p1b": [(55_000, 32, P), (10_000, 17, S)],
    "flag22_pupil18": [(70_000, 22, P), (20_000, 18, S), (0, 1, {})],
    "both_flags": [(70_000, 22, P), (20_000, 18, S | P), (0, 1, {})],
    "no_flag": [(70_000, 22, {}), (20_000, 18, S), (0, 1, {})],
    "20_17_baby": [(70_000, 20, {}), (20_000, 17, {}), (0, 1, {})],
    "20_17_baby_no_school": [(70_000, 20, {}), (20_000, 17, NO), (0, 1, {})],
    "20_16_baby_no_school": [(70_000, 20, {}), (20_000, 16, NO), (0, 1, {})],
    "lone17": [(85_000, 17, {}), (0, 1, {})],
    "all_false": [(50_000, 18, S | F), (40_000, 18, S | F), (0, 1, F)],
    "close_parent": [(55_000, 33, {}), (10_000, 18, S)],
}


def test_show():
    out = []
    for name, members in CASES.items():
        people = {}
        for i, (pay, age, more) in enumerate(members):
            row = {"age": age, "savings_interest_income": pay} | more
            people[f"m{i}"] = {k: {2026: v} for k, v in row.items()}
        sim = Simulation(
            situation={
                "people": people,
                "benunits": {"b": {"members": list(people)}},
                "households": {"h": {"members": list(people)}},
            },
            reform={"gov.contrib.conservatives.cb_hitc_household": {"2026": True}},
        )
        cb = round(float(sim.calculate("child_benefit", 2026)[0]), 2)
        out.append(f"@@ {name}: cb {cb} charge {sim.calculate('CB_HITC', 2026)}")
    print("\n" + "\n".join(out))
    pytest.fail("told", pytrace=False)
