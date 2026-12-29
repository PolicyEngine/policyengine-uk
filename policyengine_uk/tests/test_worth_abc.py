"""The reader's three households, each with wages a penny lower and higher, on whichever version this lies on."""
import pytest
from policyengine_uk import Simulation

HOMES = {
    "A": dict(employment_income=56_347.16, property_income=37_587.295, trading_loss=43_664.455, employee_pension_contributions=50_270, employer_pension_contributions=29_730),
    "B": dict(employment_income=84_380.06, property_income=4_837.24, trading_loss=38_947.085, gift_aid=0.17, capital_gains=10_000, employee_pension_contributions=50_269, employer_pension_contributions=29_731),
    "C": dict(employment_income=121_078.94, benefits_in_kind=18_398.18, trading_loss=46_753.76, charitable_investment_gifts=42_453.36, employee_pension_contributions=50_270, employer_pension_contributions=29_730),
    "headline": dict(employment_income=90_000.02, benefits_in_kind=10_268.02, trading_loss=49_998.04, employee_pension_contributions=50_270, employer_pension_contributions=29_730),
}


def test_abc():
    out = []
    for name, home in HOMES.items():
        for step in (-0.01, 0, 0.01):
            person = {k: {2026: v} for k, v in {**home, "age": 35, "employment_income": home["employment_income"] + step}.items()}
            s = Simulation(situation={"people": {"p": person}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "region": {2026: "LONDON"}}}})
            out.append(f"MEASURED|{name}|{step}|{s.calculate('low_earners_pension_payment', 2026)[0]:.2f}|{s.calculate('net_income', 2026)[0]:.4f}")
    pytest.fail("\n".join(out))
