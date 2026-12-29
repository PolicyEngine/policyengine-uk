import pytest
from policyengine_uk import Simulation
S = dict(current_education="TERTIARY", is_parent=True)
def run(year=2026, married=True, **people):
    s = Simulation(situation={"people": {i: {k: {year: v} for k, v in p.items()} for i, p in people.items()}, "benunits": {"b": {"members": list(people), "is_married": {year: married}}}, "households": {"h": {"members": list(people), "region": {year: "LONDON"}}}})
    return [[round(float(x), 2) for x in s.calculate(n, year)] for n in ("adult_dependants_grant", "parents_learning_allowance")]
def test_pairs():
    P = dict(is_parent=True); out = []
    H = {}
    for pay in (0, 16000, 20000):
        H[f"marked grandmother, unmarked spouse {pay}"] = dict(g=dict(age=64, **P), s=dict(age=30, **S), p=dict(age=32, employment_income=pay), c=dict(age=5))
        H[f"marked grandmother, marked spouse {pay}"] = dict(g=dict(age=64, **P), s=dict(age=30, **S), p=dict(age=32, employment_income=pay, **P), c=dict(age=5))
        H[f"unmarked grandmother, unmarked spouse {pay}"] = dict(g=dict(age=64), s=dict(age=30, **S), p=dict(age=32, employment_income=pay), c=dict(age=5))
        H[f"older child 19, spouse 18 {pay}"] = dict(s=dict(age=38, **S), k=dict(age=19), p=dict(age=18, employment_income=pay, **P), c=dict(age=2))
        H[f"stepfather home, mother {pay}"] = dict(f=dict(age=47), m=dict(age=45, employment_income=pay, **P), s=dict(age=20, **S), c=dict(age=1))
        H[f"spouse 17 unmarked {pay}"] = dict(s=dict(age=38, **S), p=dict(age=17, employment_income=pay), c=dict(age=2))
        H[f"daughter 16 marked, spouse {pay}"] = dict(s=dict(age=38, **S), p=dict(age=40, employment_income=pay), d=dict(age=16, **P), c=dict(age=1))
    for k, h in H.items():
        try: got = run(**h)
        except Exception as e: got = f"STOP {type(e).__name__} {str(e)[:100]}"
        out.append(f"MEASURED|{k}|{got}")
    pytest.fail("\n".join(out))
