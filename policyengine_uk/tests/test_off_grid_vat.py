import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "liquid,solid,housing,confirmed",
    [
        (0, 0, 1050, True),
        (0.01, 0, 1050, True),
        (1049.99, 0, 1050, True),
        (0, 1050, 1050, True),
        (1050.01, 0, 1050, True),
        (630, 420, None, True),
        (630, 420, 525, True),
        (1050, 0, 1050, False),
    ],
)
def test_domestic_bills(liquid, solid, housing, confirmed):
    bills = {
        "liquid_fuel_consumption": liquid,
        "solid_fuel_consumption": solid,
        "petrol_spending": 500,
    }
    if housing is not None:
        bills["housing_water_and_electricity_consumption"] = housing
    if confirmed:
        bills["confirmed_off_grid_heating_bills"] = True
    sim = Simulation(
        situation={
            "people": {"adult": {"age": {2026: 42}}},
            "households": {
                "home": {
                    "members": ["adult"],
                    **{name: {2026: value} for name, value in bills.items()},
                }
            },
        }
    )
    gross = liquid + solid if housing is None else min(liquid + solid, housing)
    for name in ("domestic_energy_vat", "baseline_domestic_energy_vat"):
        assert sim.calculate(name, 2026)[0] == pytest.approx(
            gross / 1.05 * 0.05 if confirmed else 0, abs=0.01
        )
        assert sim.calculate(name, 2027)[0] == pytest.approx(0, abs=0.01)
