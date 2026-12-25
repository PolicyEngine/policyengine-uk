"""Throwaway: a few named homes."""
import pytest
from policyengine_uk import Simulation
L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
CASES = {
 "wales child5 loan 9090": ("WALES", None, (5,), 0, {L: 9_090}),
 "wales child5,8 loan 13500": ("WALES", None, (5, 8), 0, {L: 13_500}),
 "merton child5 loan 9090": ("ENGLAND", "MERTON", (5,), 0, {L: 9_090}),
 "newham child5 loan 9090": ("ENGLAND", "NEWHAM", (5,), 0, {L: 9_090}),
 "scot pay9000 grant 9090/4": ("SCOTLAND", None, (5,), 9_000, {G: 9_090, N: 4}),
 "wales pay9000 grant 9090/4": ("WALES", None, (5,), 9_000, {G: 9_090, N: 4}),
 "scot grant 12990": ("SCOTLAND", None, (5,), 0, {G: 12_990}),
 "scot grant 9990 rent7000": ("SCOTLAND", None, (5,), 0, {G: 9_990}),
}
@pytest.mark.parametrize("name", CASES)
def test_named(name):
    c, la, kids, pay, st = CASES[name]
    y = lambda d: {k: {2026: v} for k, v in d.items()}
    out = []
    for s in ({}, st):
        P = {"a": y({"age": 35, "council_tax_benefit_reported": 100, "employment_income": pay, "weekly_hours": 16 if pay else 0, **s}), **{f"k{i}": y({"age": k}) for i, k in enumerate(kids)}}
        sim = Simulation(situation={"people": P, "benunits": {"b": {"members": list(P), **y({"would_claim_uc": True, "claims_all_entitled_benefits": True, "uc_housing_costs_element": 7_000 if "rent" in name else 0, "uc_deduction_rate": 0})}},
            "households": {"h": {"members": list(P), **y({"country": c, "region": "LONDON" if la else c, "council_tax": 1_800, "savings": 0, **({"local_authority": la} if la else {})})}}})
        out.append([round(float(sim.calculate(v, 2026)[0]), 2) for v in ("universal_credit", "simulated_council_tax_reduction_benunit")])
    pytest.fail(f"{name}: without {out[0]} with {out[1]}")
