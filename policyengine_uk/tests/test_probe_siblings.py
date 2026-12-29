import pytest
from policyengine_uk import Simulation
A = dict(date_of_birth=20050601, care_hours=16); B = dict(date_of_birth=20061201, care_hours=16)
AGE = {2022: (17, 15), 2023: (18, 16), 2024: (19, 17), 2025: (20, 18), 2026: (21, 19)}
def grants(year, last=None, same=None):
    a, b = AGE[year]
    people = {"parent": {"age": 41 + year - 2022}, "a": dict(A, age=a), "b": dict(B, age=b)}
    if last: people["b"]["young_carer_grant_last_application"] = last
    v = Simulation(situation={"people": {"x": {"age": {year: 30}}}}).tax_benefit_system.variables
    s = Simulation(situation={"people": {i: {k: {year: x} for k, x in p.items() if k in v} for i, p in people.items()}, "benunits": {"p": {"members": ["parent"]}, "a": {"members": ["a"]}, "b": {"members": ["b"]}}, "households": {"h": {"members": list(people), "region": {year: "SCOTLAND"}}}})
    return [round(float(x), 2) for x in s.calculate("young_carer_grant", year)]
def test_siblings():
    out = []
    for args in [(2022,), (2023,), (2024,), (2025,), (2026,), (2026, 20250602)]:
        try: got = grants(*args)
        except Exception as e: got = f"STOP {type(e).__name__} {str(e)[:150]}"
        out.append(f"MEASURED|{args}|{got}")
    pytest.fail("\n".join(out))
