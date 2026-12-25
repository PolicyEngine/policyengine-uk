"""Throwaway: Savings Credit where the taper leaves exactly nil."""
from policyengine_uk import Simulation


def test_look():
    # 60% x (11,809.20 - 10,310.04) = 40% x (14,057.94 - 11,809.20) = 899.496
    out = []
    for pension in (6_997.93, 6_997.94, 6_997.95, 6_998.94):
        sim = Simulation(
            situation={
                "people": {"p": {"age": {2025: 80}, "state_pension": {2025: pension},
                                 "self_employment_income": {2025: 7_320}}},
                "benunits": {"b": {"members": ["p"], "would_claim_pc": {2025: True},
                                   "would_claim_uc": {2025: False},
                                   "claims_all_entitled_benefits": {2025: True}}},
                "households": {"h": {"members": ["p"], "region": {2025: "WALES"},
                                     "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                                     "rent": {2025: 7_800}, "savings": {2025: 0}}},
            }
        )
        out.append((pension, *[float(sim.calculate(v, 2025)[0]) for v in (
            "pension_credit_income", "savings_credit",
            "in_receipt_of_savings_credit_only", "housing_benefit_applicable_income",
            "housing_benefit")]))
    raise AssertionError("LOOK " + repr(out))
