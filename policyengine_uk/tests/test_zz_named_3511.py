"""Throwaway, not for merging: the figures of the description."""
import numpy as np
import pytest
from policyengine_uk import Simulation

L, G, N = "student_loan_counted_for_benefits", "student_grant_counted_for_benefits", "uc_student_income_assessment_periods"
C = "simulated_council_tax_reduction_benunit"


def home(adults, kids, place, year=2026, **bu):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    P = {f"a{i}": y({"age": 35, "would_claim_scp": True, "would_claim_child_benefit": True, **a}) for i, a in enumerate(adults)} | {f"k{i}": y({"age": a}) for i, a in enumerate(kids)}
    c, _, la = place.partition(":")
    return Simulation(situation={"people": P, "benunits": {"b": {"members": list(P), **y({"would_claim_uc": True, "claims_all_entitled_benefits": True, "uc_housing_costs_element": 0, "uc_deduction_rate": 0, "is_married": len(adults) == 2, **bu})}},
                                 "households": {"h": {"members": list(P), **y({"country": c, "region": "LONDON" if la or c == "ENGLAND" else c, "council_tax": 1800, "savings": 0, **({"local_authority": la} if la else {})})}}})


def v(sim, *names, year=2026):
    return " ".join(f"{n.split('_council')[0][-22:]}={float(np.array(sim.calculate(n, year)).sum()):.2f}" for n in names)


def test_named():
    U, P, D, S = "universal_credit", "universal_credit_pre_benefit_cap", "uc_deductions", "scottish_child_payment"
    E, W_, SC = "ENGLAND", "WALES", "SCOTLAND"
    o = []
    a = lambda name, sim, *names: o.append(f"{name}: {v(sim, *names)}")
    a("1 7421.58", home([{"employment_income": 19500}], [5, 8], E), U)
    a("1 5811.63 counted 1610.01", home([{"employment_income": 19500, G: 2600}], [5, 8], E), U, "uc_student_income")
    a("2 4847.58", home([{"employment_income": 26000}], [5, 8], E), U)
    a("2 1211.91", home([{"employment_income": 26000, L: 6000}], [5, 8], E), U)
    a("2 1084.44/127.47", home([{"employment_income": 26000, L: 6000}], [5, 8], E, uc_deduction_rate=.1), U, D)
    a("3 0.12", home([{"employment_income": 25010, L: 6559.61, N: 12}], [5, 8], E), U)
    a("3 0", home([{"employment_income": 25010, L: 6559.62, N: 12}], [5, 8], E), U)
    a("4 .12 1466.40", home([{"spousal_maintenance_income": 1200.05, G: 2265.48, N: 12}], [5], SC, uc_earned_income=12000.96), U, S)
    a("5 2122.77 63.75", home([{G: 12990}], [5], SC, uc_deduction_rate=.05), U, D)
    a("5 255", home([{G: 1320, N: 12}], [5], SC, uc_deduction_rate=.05), D)
    a("6 0 0", home([{G: 16384.62, N: 12}], [5], SC, uc_housing_costs_element=6318.60), U, S)
    a("6 before", home([{G: 16384.50, N: 12}], [5], SC, uc_housing_costs_element=6318.60), U, S)
    a("7 1558.16 aa 10680.80", home([{G: 13320, N: 12}], [5], SC), C, "council_tax_reduction_working_age_applicable_amount")
    a("7 1458.08 aa 10917.40", home([{G: 13320, N: 12}], [5], W_), C, "council_tax_reduction_working_age_applicable_amount")
    for p, x in ((W_, 1562.08), (E + ":KINGSTON_UPON_THAMES", 1286.27), (E + ":MERTON", 1286.27), (E + ":WESTMINSTER", 1286.27), (E + ":NEWHAM", 617.84)):
        a(f"7 {x}", home([{L: 13320, N: 12}], [5], p), C)
    a("8 1800", home([{L: 9090}], [5], W_), C)
    a("8 1639.67", home([{L: 13500}], [5, 8], W_), C)
    a("8 1111.14", home([{"employment_income": 9000, G: 9090, N: 4}], [5], SC), C)
    a("8 1666.70", home([{"employment_income": 9000}], [5], SC), C)
    a("9 22383.39 19781.46 2601.93", home([{L: 12000}], [5, 8], E, uc_housing_costs_element=21000), P, U, "uc_benefit_cap_reduction")
    a("9 all kids 3,8", home([{L: 12000, N: 9}], [3, 8], E, uc_housing_costs_element=21000), P, U)
    x, z = home([{"employment_income": 14000}], [3, 5], SC), home([{"employment_income": 14000, L: 14000, N: 12}], [3, 5], SC)
    a("12 before", x, U, S)
    a("12 after 9591.72 2932.80 less", z, U, S)
    a("13 7010.01", home([{L: 8000}], [], SC, 2023), "uc_student_income") if False else None
    o.append("13 7010.01: " + v(home([{L: 8000}], [], SC, 2023), "uc_student_income", year=2023))
    a("14 1491.91", home([{L: 9090}], [5], W_, universal_credit=2186.52), C)
    for n, want in ((9, 1665), (12, 1800)):
        a(f"11 {want}", home([{"age": 70, "state_pension": 5000}, {"age": 60, "employment_income": 6000, L: 20000 if n == 9 else 26000, N: n}], [], E + ":MERTON", uc_housing_costs_element=6000), C)
    a("11 1260", home([{"age": 70, "state_pension": 5000}, {"age": 60, "employment_income": 6000}], [], E + ":MERTON", uc_housing_costs_element=6000), C)
    pytest.fail("\n".join(x for x in o if x))
