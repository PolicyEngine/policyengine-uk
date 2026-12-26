import pytest
from policyengine_uk import Simulation

SMI = "support_for_mortgage_interest_"


def row(name, year, debt, owner, owner_close, adult_age, adult_close, phase=False, region="SOUTH_EAST", award=None, saved=False):
    adult = {"age": adult_age, "esa_income_reported": 3700, "smi_esa_assessment_phase": phase}
    own = {"age": 50}
    fam = {"would_claim_uc": False, "would_claim_uc_at_legacy_closure": owner_close, SMI + "loan_capital": debt}
    if owner == "esa":
        own["esa_income_reported"] = 4000
    if owner == "is":
        fam["income_support"] = 4000
    y = lambda d: {k: {year: v} for k, v in d.items()}
    sim = Simulation(
        situation={
            "people": {"o": y(own), "a": y(adult)},
            "benunits": {
                "of": {"members": ["o"], **y(fam)},
                "af": {"members": ["a"], **y({"would_claim_uc": False, "would_claim_uc_at_legacy_closure": adult_close, SMI + "loan_capital": 0})},
            },
            "households": {"h": {"members": ["o", "a"], **y({"region": region, "tenure_type": "OWNED_WITH_MORTGAGE"})}},
        }
    )
    c = lambda v: [round(float(x), 2) for x in sim.calculate(v, year)]
    return f"{name:34} {year} debt {debt:>7} loan {c(SMI+'loan')[0]:>9} ded {c(SMI+'non_dependant_deductions')[0]:>9} uc {c('universal_credit')} esa {c('esa_income')} full {debt*0.0366:.2f}"


def test_table():
    out = [""]
    for debt in (15_000, 26_000, 28_900, 57_000, 60_000, 200_000):
        out.append(row("ESA owner stays, u25 moves to UC", 2026, debt, "esa", False, 23, True))
    out.append(row("same, NI", 2026, 26_000, "esa", False, 23, True, region="NORTHERN_IRELAND"))
    out.append(row("same, adult closure false", 2026, 26_000, "esa", False, 23, False))
    out.append(row("same, adult 30", 2026, 26_000, "esa", False, 30, True))
    out.append(row("same, adult in phase", 2026, 26_000, "esa", False, 23, True, phase=True))
    out.append(row("ESA owner moves to UC", 2026, 26_000, "esa", True, 23, True))
    out.append(row("IS owner, u25 moves to UC", 2026, 26_000, "is", False, 23, True))
    out.append(row("ESA owner, u25 on ESA", 2025, 26_000, "esa", False, 23, True))
    pytest.fail("\n".join(out))
