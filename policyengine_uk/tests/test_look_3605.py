import numpy as np
from policyengine_uk import Simulation


def sim(year, person, benunit=None, home=None):
    at = lambda d: {k: {year: v} for k, v in d.items()}
    return Simulation(situation={"people": {"p": at(person)}, "benunits": {"b": {"members": ["p"], **at(benunit or {})}}, "households": {"h": {"members": ["p"], **at({"country": "SCOTLAND", **(home or {})})}}})


def test_look():
    rows = []
    V = ["carers_allowance", "carer_support_payment", "carers_allowance_supplement", "scottish_carer_supplement", "social_security_income", "income_tax", "pension_credit", "housing_benefit", "universal_credit", "council_tax_benefit", "household_net_income"]
    tenant = {"tenure_type": "RENT_FROM_COUNCIL", "rent": 9000, "council_tax": 1500}
    P = {"age": 70, "care_hours": 40, "state_pension": 0, "private_pension_income": 15000}
    cases = {
        "2018 example": (2018, {"age": 40, "care_hours": 40}, None, None),
        "2025 worker 10000": (2025, {"age": 40, "care_hours": 40, "employment_income": 10000}, None, None),
        "2025 worker 10000 none": (2025, {"age": 40, "care_hours": 40, "employment_income": 10000, "carers_allowance_supplement": 0}, None, None),
        "2025 pensioner": (2025, P, None, tenant),
        "2025 pensioner none": (2025, {**P, "carers_allowance_supplement": 0}, None, tenant),
        "2026 pensioner": (2026, P, None, tenant),
        "2026 pensioner none": (2026, {**P, "scottish_carer_supplement": 0}, None, tenant),
        "2025 legacy worker": (2025, {"age": 40, "care_hours": 40, "employment_income": 9000}, {"would_claim_uc": False}, tenant),
        "2025 legacy worker none": (2025, {"age": 40, "care_hours": 40, "employment_income": 9000, "carers_allowance_supplement": 0}, {"would_claim_uc": False}, tenant),
        "2026 csp": (2026, {"age": 40, "care_hours": 40}, None, None),
        "2026 ca": (2026, {"age": 90, "carers_allowance": 1000}, None, None),
    }
    for name, (year, *args) in cases.items():
        s = sim(year, *args)
        rows.append(name + " | " + " ".join(f"{v}={float(np.sum(s.calculate(v, year))):.2f}" for v in V))
    assert False, "\nLOOK " + "\nLOOK ".join(rows)
