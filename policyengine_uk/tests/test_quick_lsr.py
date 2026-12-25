"""Throwaway look for the check of 2823."""
import pytest
from policyengine_uk import Simulation

SPAN = "2030-04-06.2100-12-31"
REFORM = {
    "gov.dwp.universal_credit.means_test.reduction_rate": {SPAN: 0.5},
    "gov.simulation.labour_supply_responses.income_elasticity": {SPAN: -0.1},
}


def sim(pension):
    return Simulation(
        situation={
            "people": {"p": {"age": {2030: 40}, "employment_income_before_lsr": {2030: 60_000}, "private_pension_income": {2030: pension}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        },
        reform=REFORM,
    )


def test_look():
    start = sim(20_000).calculate("employment_income_behavioral_response", 2030)
    late = sim(0)
    late.set_input("private_pension_income", 2030, [20_000])
    pytest.fail(f"LOOK start {start} late {late.calculate('employment_income_behavioral_response', 2030)}")
