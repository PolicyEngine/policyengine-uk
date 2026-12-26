import json, numpy as np, pytest
from policyengine_uk import Simulation
def home(families, year, names):
    people, bus = {}, {}
    for f, fam in enumerate(families):
        ms = []
        for n, i in enumerate(fam):
            k = f"p{f}{n}"; ms.append(k); people[k] = {a: {year: b} for a, b in {**i, "is_household_head": f == n == 0}.items()}
        bus[f"b{f}"] = {"members": ms, "would_claim_uc": {year: False}, "would_claim_tfc": {year: False}}
    s = Simulation(situation={"people": people, "benunits": bus, "households": {"h": {"members": list(people), "region": {year: "NORTH_WEST"}}}})
    return {n: np.round(np.asarray(s.calculate(n, year), dtype=float), 2).tolist() for n in names}
S = {"age": 30, "in_HE": True}; P = {"age": 32, "in_HE": False}
A = ["maintenance_loan_household_income", "maintenance_loan"]
H = ["household_net_income", "adult_dependants_grant", "parents_learning_allowance"]
CASES = {
 "2105": ([[{**S, "employment_income": 2105}, {**P, "employment_income": 25000}]], 2024, A + ["household_net_income"]),
 "15000": ([[{**S, "employment_income": 15000}, {**P, "employment_income": 25000}]], 2024, A + ["household_net_income"]),
 "adg": ([[{**S, "employment_income": 8000}, {**P, "employment_income": 10000}]], 2025, A + H),
 "one family": ([[{"age": 48, "in_HE": False, "employment_income": 30000}, {"age": 19, "in_HE": True, "employment_income": 0}]], 2024, A),
 "own family": ([[{"age": 48, "in_HE": False, "employment_income": 30000}], [{"age": 19, "in_HE": True, "employment_income": 0}]], 2024, A),
 "pension": ([[S, {**P, "employment_income": 30000, "employee_pension_contributions": 2000}]], 2024, A),
 "self": ([[{**S, "self_employment_income": 6000}, {**P, "employment_income": 25000}]], 2024, A),
 "sibling": ([[{"age": 48, "in_HE": False, "employment_income": 30000}, {"age": 47, "in_HE": False}, {"age": 19, "in_HE": True}, {"age": 18, "in_HE": False, "employment_income": 6000}]], 2024, A),
}
@pytest.mark.parametrize("case", CASES)
def test_probe(case):
    pytest.fail(f"{case}: " + json.dumps(home(*CASES[case])), pytrace=False)
