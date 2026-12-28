"""A throwaway look at the description's homes. It ends red on purpose, to print its table."""

import pytest

LONE = {"age": 35, "income_support_reported": 4706}
CA = {**LONE, "care_hours": 35}
NO = {**CA, "would_claim_carers_allowance": False}
IB = "incapacity_benefit"
RENT = {"rent": 7800, "tenure_type": "RENT_FROM_COUNCIL"}
S = "support_for_mortgage_interest_"
LOAN = {S + "loan_capital": 200_000, S + "months_on_benefit": 12}
HOMES = {
    "worked": (2024, LONE, 3, {"afcs_reported": 5000}),
    "iidb": (2024, LONE, 3, {"iidb_reported": 5000}),
    "sda": (2024, LONE, 3, {"sda_reported": 1}),
    "rent": (2024, NO, 0, {"iidb_reported": 7200}, RENT),
    "rentpip": (2024, NO, 0, {"iidb_reported": 7200, "pip_m": 1300}, RENT),
    "rentdis": (2024, NO, 0, {"iidb_reported": 7200, "pip_m": 1300, "is_disabled_for_benefits": True}, RENT),
    "ltib": (2024, LONE, 3, {"iidb_reported": 1000, IB: 3000, IB + "_long_term": 1}),
    "unknown": (2024, LONE, 3, {"iidb_reported": 1000, IB: 3000}),
    "pay": (2024, CA, 0, {"employment_income": 1040, "afcs_reported": 1040}),
    "wwp42": (2024, CA, 0, {"war_widows_pension_reported": 42.69 * 52}),
    "wwp81": (2024, CA, 0, {"war_widows_pension_reported": 81.90 * 52}),
    "wwp100": (2024, CA, 0, {"war_widows_pension_reported": 5200}),
    "supp": (2024, LONE, 3, {"war_widows_pension_reported": 161.92 * 52}),
    "mob": (2024, LONE, 3, {"afcs_reported": 178.55 * 52}),
    "mobfix": (2024, LONE, 3, {"afcs_reported": 178.55 * 52, "war_pension_mobility_supplement": 84.55 * 52}),
    "two": (2024, LONE, 3, {"afcs_reported": 1040}),
    "twofix": (2024, LONE, 3, {"afcs_reported": 1040, "afcs_guaranteed_income_payment": 520}),
    "ma": (2024, LONE, 3, {"pip_m": 1300, "maternity_allowance_reported": 56 * 39}),
    "mafix": (2024, LONE, 3, {"pip_m": 1300, "maternity_allowance_reported": 56 * 39, "maternity_allowance_weeks": 39}),
    "late": (2024, LONE, 3, {"afcs_reported": 4888}),
    "fire": (2024, CA, 36, {"iidb_reported": 104}),
    "smp": (2024, LONE, 3, {"iidb_reported": 1040, "statutory_maternity_pay": 3120}),
    "smi": (2025, LONE, 3, {"iidb_reported": 5000}, {}, LOAN),
    "ma18": (2018, CA, 0, {"pip_m": 1300, "maternity_allowance_reported": 1451.8}),
    "y26": (2026, LONE, 3, {"iidb_reported": 1000}),
}


def test_body():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    out = []
    for name, (y, who, other, extra, *more) in HOMES.items():
        home, family = (more + [{}, {}])[:2]
        people = {"a": {**who, **extra}}
        if other:
            people["b"] = {"age": other}
        if name == "fire":
            people["b"]["employment_income"] = 1040
        at = lambda d: {k: {y: v} for k, v in d.items() if k in system.variables}
        claims = {"would_claim_IS": True, "would_claim_uc": False, "would_claim_pc": False}
        sim = Simulation(situation={
            "people": {n: at(p) for n, p in people.items()},
            "benunits": {"u": {"members": list(people), **at({**claims, **family})}},
            "households": {"h": {"members": list(people), **at(home)}},
        })
        got = [sim.calculate(v, y).sum() for v in (
            "income_support", "housing_benefit", "targeted_childcare_entitlement", S + "loan")]
        out.append(f"BZ {name} " + " ".join(f"{x:.2f}" for x in got))
    pytest.fail("start\n" + "\n".join(out), pytrace=False)
