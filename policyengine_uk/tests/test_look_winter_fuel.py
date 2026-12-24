from policyengine_uk import Simulation


def test_look():
    sim = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2028: 72},
                    "employment_income": {2028: 33_756.94},
                    "private_pension_income": {2028: 112.19},
                    "state_pension_reported": {2028: 0},
                    "property_income": {2028: 1_015.42},
                    "savings_interest_income": {2028: 17.76},
                    "dividend_income": {2028: 97.69},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2028: "LONDON"}}},
        }
    )
    found = {
        v: float(sim.calculate(v, 2028).sum())
        for v in (
            "total_income",
            "winter_fuel_payment",
            "winter_fuel_payment_charge",
            "state_pension",
        )
    }
    assert found == {}
