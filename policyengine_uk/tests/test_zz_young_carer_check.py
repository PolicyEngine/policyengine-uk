"""Throwaway table: prints amounts and fails on purpose."""

from policyengine_uk import Simulation

PARENT = {"age": 45, "employment_income": 12_000}


def kid(age, hours=21, **k):
    return {"age": age, "care_hours": hours, **k}


OFF = {"cares_for_severely_disabled_person": False}
CASES = [
    ("one carer 18", 2026, [PARENT, kid(18)]),
    ("two siblings", 2026, [PARENT, kid(18), kid(16)]),
    ("three siblings", 2026, [PARENT, kid(19), kid(17), kid(16)]),
    ("three siblings, two set false", 2026, [PARENT, kid(19), kid(17, **OFF), kid(16, **OFF)]),
    ("three siblings, no care", 2026, [PARENT, kid(19, 0), kid(17, 0), kid(16, 0)]),
    ("three siblings", 2023, [PARENT, kid(18), kid(17), kid(16)]),
    ("three siblings, no care", 2023, [PARENT, kid(18, 0), kid(17, 0), kid(16, 0)]),
    ("carer 18, limit 19", 2020, [PARENT, kid(18)]),
    ("carer 18, limit 19", 2024, [PARENT, kid(18)]),
    ("carer 18.75, limit 19", 2024, [PARENT, kid(18.75)]),
    ("carer 19 whole number", 2025, [PARENT, kid(19)]),
    ("carer 19.95", 2025, [PARENT, kid(19.95)]),
]


def test_table():
    rows = []
    for name, year, members in CASES:
        names = [f"p{i}" for i in range(len(members))]
        s = Simulation(
            situation={
                "people": {
                    n: {k: {year: v} for k, v in m.items()}
                    for n, m in zip(names, members)
                },
                "benunits": {"b": {"members": names}},
                "households": {"h": {"members": names, "region": {year: "SCOTLAND"}}},
            }
        )
        try:
            grant = [round(float(x), 2) for x in s.calculate("young_carer_grant", year)]
        except Exception:
            grant = "no such variable"
        net = float(s.calculate("household_net_income", year)[0])
        rows.append(f"{year} | {name} | {grant} | net {net:.2f}")
    raise AssertionError("TABLE\n" + "\n".join(rows))
