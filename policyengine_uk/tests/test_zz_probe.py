import numpy as np
from policyengine_uk import Simulation

S = {
    "age": 40,
    "is_parent": True,
    "current_education": "TERTIARY",
    "childcare_grant_full_time_student": True,
    "maintenance_loan_in_higher_education": True,
}
KID = {"age": 5, "childcare_expenses": 15_000}
TEEN = {"age": 17, "current_education": "UPPER_SECONDARY"}


def teen(**x):
    return [S, KID, {**TEEN, **x}]


def lone(kid=None, **s):
    return [{**S, **s}, {**KID, **(kid or {})}]


def couple(partner, **s):
    return [{**S, **s}, {"age": 40, "is_parent": True, **partner}, KID]


CASES = {
    "teen 12000": teen(employment_income=12_000),
    "teen 12000 ssp1000": teen(employment_income=12_000, statutory_sick_pay=1_000),
    "teen 12000 esa2000": teen(employment_income=12_000, esa_contrib_reported=2_000),
    "teen 12000 ib2000": teen(
        employment_income=12_000, incapacity_benefit_reported=2_000
    ),
    "teen 15000": teen(employment_income=15_000),
    "teen 15000 esa2000": teen(employment_income=15_000, esa_contrib_reported=2_000),
    "teen esa14000 only": teen(esa_contrib_reported=14_000),
    "teen savings 13000 esa 9000": teen(
        savings_interest_income=13_000, esa_contrib_reported=9_000
    ),
    "teen savings 13000": teen(savings_interest_income=13_000),
    "teen dividends 13000 ssp 9000": teen(
        dividend_income=13_000, statutory_sick_pay=9_000
    ),
    "teen dividends 13000": teen(dividend_income=13_000),
    "teen profit 14000 esa 2000": teen(
        self_employment_income=14_000, esa_contrib_reported=2_000
    ),
    "teen profit 14000": teen(self_employment_income=14_000),
    "teen smp1000 12000": teen(employment_income=12_000, statutory_maternity_pay=1_000),
    "child lump 900": lone({"lump_sum_income": 900}, maintenance_income=9_700),
    "child trading 900": lone(
        {"self_employment_income": 900, "self_employment_gross_receipts": 900},
        maintenance_income=9_700,
    ),
    "child isa 900": lone({"tax_free_savings_income": 900}, maintenance_income=9_700),
    "own div 24000 spouse 22000": couple(
        {"employment_income": 22_000}, dividend_income=24_000
    ),
    "own div 50000 lone": lone({"childcare_expenses": 12_000}, dividend_income=50_000),
    "own div 24000 lone 10000": lone(
        {"childcare_expenses": 10_000}, dividend_income=24_000
    ),
    "spouse 12000 c5000": [
        S,
        {"age": 40, "is_parent": True, "employment_income": 12_000},
        {"age": 4, "childcare_expenses": 5_000},
    ],
    "spouse 12000 esa 2000": couple(
        {"employment_income": 12_000, "esa_contrib_reported": 2_000}
    ),
    "spouse 12000 lump 2000": couple(
        {"employment_income": 12_000, "lump_sum_income": 2_000}
    ),
    "spouse profit 15000 loss bf 3000": couple(
        {"self_employment_income": 15_000, "loss_relief": 3_000}
    ),
    "spouse 15000 net pay 2000": couple(
        {"employment_income": 15_000, "employee_pension_contributions": 2_000}
    ),
}
NAMES = [
    "childcare_grant",
    "childcare_grant_estimated_dependants_income",
    "dependants_grants_partner_income",
    "student_support_dependants_income",
    "student_support_partner_income",
    "parents_learning_allowance",
    "adult_dependants_grant",
]


def simulate(cases, year):
    people, benunits, households = {}, {}, {}
    for n, members in enumerate(cases):
        names = [f"p{n}_{i}" for i in range(len(members))]
        for name, m in zip(names, members):
            people[name] = {k: {year: v} for k, v in m.items()}
        benunits[f"b{n}"] = {"members": names}
        households[f"h{n}"] = {"members": names, "region": {year: "LONDON"}}
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def table(cases, year):
    s = simulate(cases, year)
    first = np.cumsum([0] + [len(c) for c in cases[:-1]])
    names = [n for n in NAMES if n in s.tax_benefit_system.variables]
    return names, np.array([np.asarray(s.calculate(n, year))[first] for n in names]).T


def test_values():
    names, values = table(list(CASES.values()), 2026)
    lines = [", ".join(names)]
    for label, row in zip(CASES, values):
        lines.append(f"{label}: " + " | ".join(f"{v:.2f}" for v in row))
    raise AssertionError("\n" + "\n".join(lines))


def test_alone_and_together():
    bad = []
    for year in (2021, 2022, 2024, 2026, 2028):
        names, values = table(list(CASES.values()), year)
        for (label, case), row in zip(CASES.items(), values):
            _, one = table([case], year)
            if not np.allclose(one[0], row, atol=0.005):
                bad.append((year, label, one[0].tolist(), row.tolist()))
    assert not bad, bad[:5]
