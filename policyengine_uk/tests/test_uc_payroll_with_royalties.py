"""UC Regulations 55(5) and 66, reported deductions beside royalties."""

import pytest

from policyengine_uk import Simulation


def test_payroll_with_royalties_and_casual_work():
    members = ["parent", "child"]
    sim = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {2026: 35},
                    "employment_income": {2026: 15_600},
                    "employment_income_tax_paid": {2026: 900},
                    "uc_national_insurance_on_earnings": {2026: 20.16 * 12},
                    "miscellaneous_income": {2026: 1_120.08},
                    "miscellaneous_income_from_royalties": {2026: 120},
                    "income_not_otherwise_charged": {2026: 1_000.08},
                },
                "child": {"age": {2026: 5}},
            },
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {2026: True},
                    "claims_all_entitled_benefits": {2026: True},
                    "uc_deduction_rate": {2026: 0},
                }
            },
            "households": {
                "home": {"members": members, "region": {2026: "SOUTH_EAST"}}
            },
        }
    )
    # £1,300 + £83.34 - £75 - £20.16 = £1,288.18 before the
    # £0.08 × 20% / 12 tax estimate. Royalties come off in full.
    # £728.84 - 55% × (£1,288.18 - £710) - £10 = £400.84 to pennies.
    monthly = sim.calculate("universal_credit", 2026)[0] / 12
    assert monthly == pytest.approx(400.8400, abs=0.005)
