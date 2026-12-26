"""Throwaway comparison on made-up households. Not for merging."""

import pytest
from policyengine_uk import Simulation

SMI = "support_for_mortgage_interest_"


def row(name, year, owner, family, adult, adult_family, region="SOUTH_EAST"):
    y = lambda d: {k: {year: v} for k, v in d.items()}
    sim = Simulation(
        situation={
            "people": {"o": y({"age": 50, **owner}), "a": y(adult)},
            "benunits": {"of": {"members": ["o"], **y(family)}, "af": {"members": ["a"], **y(adult_family)}},
            "households": {"h": {"members": ["o", "a"], **y({"region": region, "tenure_type": "OWNED_WITH_MORTGAGE"})}},
        }
    )
    c = lambda v: [round(float(x), 2) for x in sim.calculate(v, year)]
    return f"{name:44} loan {c(SMI + 'loan')[0]} ded {c(SMI + 'non_dependant_deductions')[0]} uc {c('universal_credit')}"


def test_table():
    C = SMI + "loan_capital"
    esa = {"age": 23, "esa_income_reported": 3700}
    w = {"age": 30, "employment_income": 40_000, "weekly_hours": 40}
    IS = {"income_support": 4000}
    out = [
        "",
        row("IS 26000, adult family false only", 2025, {}, {C: 26_000, **IS}, esa, {"would_claim_uc": False}),
        row("IS 26000, both false", 2025, {}, {C: 26_000, **IS, "would_claim_uc": False}, esa, {"would_claim_uc": False}),
        row("IS 26000, none entered", 2025, {}, {C: 26_000, **IS}, esa, {}),
        row("IS 200000, 40000 worker, none entered", 2025, {}, {C: 200_000, **IS}, w, {}),
        row("IS 200000, 40000 worker, owner false", 2025, {}, {C: 200_000, **IS, "would_claim_uc": False}, w, {}),
    ]
    off = {"would_claim_uc": False}
    for region in ("SOUTH_EAST", "NORTHERN_IRELAND"):
        out.append(row(f"ESA owner to UC at closure, worker {region[:5]}", 2026, {"esa_income_reported": 4000}, {C: 200_000, **off}, w, off, region))
        out.append(row(f"ESA owner stays, worker {region[:5]}", 2026, {"esa_income_reported": 4000}, {C: 200_000, **off, "would_claim_uc_at_legacy_closure": False}, w, off, region))
    pytest.fail("\n".join(out))
