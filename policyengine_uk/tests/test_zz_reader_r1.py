"""Throwaway reader test: made-up households only."""
import pytest
from policyengine_uk import Simulation
pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def go(y, people, hh, bu={}):
    s = {"people": {k: {a: {y: b} for a, b in v.items()} for k, v in people.items()},
         "benunits": {"b": {"members": list(people), **{a: {y: v} for a, v in {"claims_all_entitled_benefits": True, "would_claim_pc": True, "would_claim_uc": False, **bu}.items()}}},
         "households": {"h": {"members": list(people), **{a: {y: v} for a, v in hh.items()}}}}
    z = Simulation(situation=s); return [round(float(z.calculate(v, y)[0]), 5) for v in ("pension_credit_income", "guarantee_credit", "savings_credit", "housing_benefit_applicable_income", "housing_benefit", "simulated_council_tax_reduction_benunit")]
H = dict(region="WALES", country="WALES", tenure_type="RENT_FROM_COUNCIL", rent=7800, council_tax=2000)
def test_show():
    out = []
    for c3 in (0, 907.4):
        out.append(("2023 couple c3", c3, go(2023, {"a": dict(age=75, state_pension=2029.81, pension_credit_reported=100, would_claim_marriage_allowance=False), "p": dict(age=62, self_employment_income=14000.69, pension_credit_self_employment_deductions=594.30, would_claim_marriage_allowance=False, ni_class_3=c3)}, {**H, "savings": 20000})))
        out.append(("2024 couple c3", c3, go(2024, {"a": dict(age=80, state_pension=3680, pension_credit_reported=100, would_claim_marriage_allowance=False), "p": dict(age=62, self_employment_income=14000.19, private_pension_income=3000, would_claim_marriage_allowance=False, ni_class_3=c3)}, {**H, "savings": 0})))
    pytest.fail("OLD\n" + "\n".join(map(str, out)), pytrace=False)
