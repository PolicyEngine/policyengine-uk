from policyengine_uk import Simulation

M = [f"2025-{m:02d}" for m in range(1, 13)]
T = [f"2025-{m:02d}" for m in range(4, 13)] + [f"2026-{m:02d}" for m in range(1, 4)]


def run(entry, name="employment_income"):
    s = Simulation(
        situation={
            "people": {"a": {"age": {"2025": 40}, name: entry}},
            "benunits": {"b": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    out = {}
    for y in (2025, 2026):
        out[y] = [
            round(float(s.calculate(v, y)[0]), 2) for v in (name, "income_tax", "national_insurance")
        ]
    return out


def test_print():
    lines = []
    for label, entry in {
        "year 64,800": {"2025": 64_800},
        "12 calendar months of 5,400": {m: 5_400 for m in M},
        "12 tax-year months of 5,400": {m: 5_400 for m in T},
        "January 5,400 only": {"2025-01": 5_400},
        "July 5,400 only": {"2025-07": 5_400},
        "July 5,400, August 2,700": {"2025-07": 5_400, "2025-08": 2_700},
        "month:2025-01:12 64,800": {"month:2025-01:12": 64_800},
    }.items():
        for name in ("employment_income", "savings_interest_income"):
            try:
                lines.append(f"{label} | {name} | {run(entry, name)}")
            except Exception as e:
                lines.append(f"{label} | {name} | {type(e).__name__} {str(e)[:200]}")
    raise AssertionError("\n" + "\n".join(lines))
