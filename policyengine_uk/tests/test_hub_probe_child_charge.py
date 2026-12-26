from policyengine_uk import Simulation


def test_probe():
    out = []
    for interest in (0, 50_000, 61_000, 80_000):
        for year in (2025, 2026):
            s = Simulation(
                situation={
                    "people": {
                        "parent": {"age": {year: 35}, "employment_income": {year: 30_000}},
                        "child": {"age": {year: 10}, "savings_interest_income": {year: interest}},
                    },
                    "benunits": {"b": {"members": ["parent", "child"]}},
                    "households": {
                        "h": {"members": ["parent", "child"], "region": {year: "LONDON"}}
                    },
                }
            )
            v = [
                [round(float(x), 2) for x in s.calculate(n, year)]
                for n in ("CB_HITC", "is_higher_earner", "child_benefit", "household_net_income")
            ]
            out.append(f"{year} interest {interest}: {v}")
    assert False, "\n" + "\n".join(out)
