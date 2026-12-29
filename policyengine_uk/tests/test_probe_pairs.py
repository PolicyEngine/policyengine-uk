import pytest
from policyengine_uk import Simulation
S = dict(current_education="TERTIARY", is_parent=True)
def run(year=2026, married=True, **people):
    s = Simulation(situation={"people": {i: {k: {year: v} for k, v in p.items()} for i, p in people.items()}, "benunits": {"b": {"members": list(people), "is_married": {year: married}}}, "households": {"h": {"members": list(people), "region": {year: "LONDON"}}}})
    return [[round(float(x), 2) for x in s.calculate(n, year)] for n in ("adult_dependants_grant", "parents_learning_allowance")]
def test_pairs():
    P = dict(is_parent=True); out = []
    D = dict(is_dependent_child_for_student_support=True)
    H = {
        "row 1: 39, spouse 19 marked 10000, child 20": dict(s=dict(age=39, **S), p=dict(age=19, employment_income=10000, **P), k=dict(age=20)),
        "row 2: 42, spouse 19 16500, dependent child 20": dict(s=dict(age=42, **S), p=dict(age=19, employment_income=16500), k=dict(age=20, **D)),
        "row 3: 42, spouse 19, dependent child 20 with 19000": dict(s=dict(age=42, **S), p=dict(age=19), k=dict(age=20, employment_income=19000, **D)),
        "row 4: 40 with child 18 10000+9000 in own parents home": dict(f=dict(age=66), m=dict(age=64), s=dict(age=40, **S), k=dict(age=18, employment_income=10000, maintenance_income=9000)),
        "row 5: 39, both marked, spouse 19 18000, child 20": dict(s=dict(age=39, **S), p=dict(age=19, employment_income=18000, **P), k=dict(age=20)),
        "row 6: 39, spouse 17, dependent child 19 with 19000": dict(s=dict(age=39, **S), p=dict(age=17), k=dict(age=19, private_transfer_income=19000, **D)),
        "row 7: 28 with child 5 15000 in own parents home": dict(f=dict(age=60), m=dict(age=58), s=dict(age=28, **S), k=dict(age=5, private_transfer_income=15000)),
        "limits row: 38, partner 17 12812, child 18": dict(s=dict(age=38, **S), p=dict(age=17, employment_income=12812), k=dict(age=18)),
        "first test: 38, partner 59 8000, child 18": dict(s=dict(age=38, **S), p=dict(age=59, employment_income=8000), k=dict(age=18, current_education="UPPER_SECONDARY")),
        "partner 19 in school, child 2": dict(s=dict(age=30, **S), p=dict(age=19, current_education="UPPER_SECONDARY"), k=dict(age=2)),
    }
    for k, h in H.items():
        try: got = run(**h)
        except Exception as e: got = f"STOP {type(e).__name__} {str(e)[:100]}"
        out.append(f"MEASURED|{k}|{got}")
    pytest.fail("\n".join(out))
