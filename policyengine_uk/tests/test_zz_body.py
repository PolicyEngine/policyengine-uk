"""A throwaway look at the description's homes. It ends red on purpose, to print its table."""

import pytest


def test_hb():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    claims = {"would_claim_IS": True, "would_claim_uc": False, "would_claim_pc": False}
    out = []

    def run(name, y, people, home, outs, years):
        at = lambda d: {k: {y: v} for k, v in d.items() if k in system.variables}
        units = {}
        for n in people:
            units.setdefault(n[-1], []).append(n)
        sim = Simulation(situation={
            "people": {n: at(p) for n, p in people.items()},
            "benunits": {u: {"members": m, **at(claims)} for u, m in units.items()},
            "households": {u: {"members": m, **at(home)} for u, m in units.items()},
        })
        got = [sim.calculate(v, t).tolist() for v in outs for t in years]
        out.append(f"BZ {name} " + " ".join(",".join(f"{x:.2f}" for x in g) for g in got))

    who = {"age": 35, "care_hours": 35, "would_claim_carers_allowance": False,
           "income_support_reported": 4706, "housing_benefit_reported": 7800, "iidb_reported": 7200}
    rent = {"rent": 7800, "tenure_type": "RENT_FROM_COUNCIL"}
    outs = ("income_support", "housing_benefit")
    run("rent", 2024, {"a": who}, rent, outs, [2024])
    run("rentpip", 2024, {"a": {**who, "pip_m": 1300}}, rent, outs, [2024])
    run("rentdis", 2024, {"a": {**who, "pip_m": 1300, "is_disabled_for_benefits": True}}, rent, outs, [2024])
    lone = {"age": 35, "income_support_reported": 4706}
    w = {**lone, "war_widows_pension_reported": 161.92 * 52, "war_widows_supplementary_pension": 119.23 * 52}
    run("uprate", 2024, {"pa": w, "ca": {"age": 3}}, {}, outs[:1], [2024, 2025])
    kid = {"age": 3}
    run("twosda", 2024, {"pa": {**lone, "sda": 5000}, "ca": kid, "pb": {**lone, "sda_reported": 1}, "cb": kid}, {}, outs[:1], [2024])
    pytest.fail("start\n" + "\n".join(out), pytrace=False)
