import pytest
from policyengine_uk import Simulation

Y = 2026
HOMES = {
    "a": (42_760.01, 8_002.085, 0),
    "b": (41_190.01, 8_002.085, 1_570),
    "c": (40_190, 9_000.001, 1_570),
    "d": (41_190.02, 8_002.07, 1_570.005),
    "limit_below": (40_200, 8_999.995, 1_570.005),
    "above": (41_197.92, 8_002.085, 1_570),
    "cancel": (40_200.001, 8_999.999, 1_570),
}


def tax(pay, interest, dividends, key):
    earner = {"age": {Y: 40}, "employment_income": {key: pay}, "savings_interest_income": {key: interest}, "dividend_income": {key: dividends}}
    s = {
        "people": {"earner": earner, "spouse": {"age": {Y: 38}}},
        "benunits": {"u": {"members": ["earner", "spouse"], "is_married": {Y: True}}},
        "households": {"h": {"members": ["earner", "spouse"], "region": {Y: "LONDON"}}},
    }
    return float(Simulation(situation=s).calculate("income_tax", Y)[0])


@pytest.mark.parametrize("name", list(HOMES))
def test_home(name):
    got = [round(tax(*HOMES[name], key), 4) for key in (Y, "month:2026-01:12")]
    pytest.fail(f"RESULT {name} {got}")
