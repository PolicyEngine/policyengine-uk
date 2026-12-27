from policyengine_uk import Simulation


def test_look():
    out = []
    for roles in (False, True):
        people = {
            "parent": dict(age=50, employment_income=95_000, charitable_investment_gifts=25_000),
            "grown": dict(age=24, employment_income=90_000),
            "child": dict(age=5),
        }
        if roles:
            for n, p in people.items():
                p["is_claimant_or_partner"] = n == "parent"
        sim = Simulation(
            situation={
                "people": {n: {k: {2026: v} for k, v in p.items()} for n, p in people.items()},
                "benunits": {"b": {"members": list(people), "would_claim_child_benefit": {2026: True}}},
                "households": {"h": {"members": list(people), "region": {2026: "LONDON"}}},
            }
        )
        out.append(sim.calculate("CB_HITC", 2026).tolist())
    assert out == [], out
