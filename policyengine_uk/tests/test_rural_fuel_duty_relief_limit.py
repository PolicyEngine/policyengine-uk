"""Rural Fuel Duty Relief cannot exceed the duty paid (#3360).

SI 2011/2935 reg. 2 confines the relief to fuel on which duty has been charged
and paid; reg. 5 makes it a repayment of 5 pence a litre.
"""

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

DUTY = "gov.hmrc.fuel_duty.petrol_and_diesel"
RELIEF = "gov.hmrc.fuel_duty.rural_fuel_duty_relief"


def results(year, changes, rows):
    """(duty, VAT change) for each (petrol litres, diesel litres, in area)."""
    names = [f"h{i}" for i in range(len(rows))]
    groups = {name: {"members": [f"p{name}"]} for name in names}
    simulation = Simulation(
        situation={
            "people": {f"p{name}": {"age": {year: 40}} for name in names},
            "benunits": groups,
            "households": {
                name: {
                    **groups[name],
                    "petrol_litres": {year: petrol},
                    "diesel_litres": {year: diesel},
                    "in_rural_fuel_duty_relief_area": {year: area},
                }
                for name, (petrol, diesel, area) in zip(names, rows)
            },
        },
        scenario=Scenario(
            parameter_changes={k: {str(year): v} for k, v in changes.items()}
        ),
    )
    return [
        simulation.calculate(name, year).tolist()
        for name in ("fuel_duty", "fuel_duty_vat_change")
    ]


# 1,000 litres. In the area, current law nets 52.95p - 5p = 47.95p.
@pytest.mark.parametrize(
    "rate, duty_in, duty_out",
    [(0, 0, 0), (0.03, 0, 30), (0.05, 0, 50), (0.06, 10, 60), (0.4, 350, 400)],
)
def test_relief_stops_at_the_duty(rate, duty_in, duty_out):
    rows = [(600, 400, True), (600, 400, False), (0, 0, True)]
    duty, vat = results(2026, {DUTY: rate}, rows)
    assert duty == pytest.approx([duty_in, duty_out, 0], abs=0.01)
    # VAT is 20% of the change in net duty: 479.50 in the area, 529.50 outside.
    expected = [0.2 * (duty_in - 479.5), 0.2 * (duty_out - 529.5), 0]
    assert vat == pytest.approx(expected, abs=0.01)


def test_a_larger_relief_stops_at_the_duty():
    duty, vat = results(2015, {RELIEF: 1}, [(1_000, 0, True), (1_000, 0, False)])
    assert duty == pytest.approx([0, 579.5], abs=0.01)
    assert vat == pytest.approx([-0.2 * 529.5, 0], abs=0.01)


@pytest.mark.parametrize("year", [2015, 2019, 2022, 2026])
def test_drawn_reforms_never_give_negative_duty(year):
    rng = np.random.default_rng(year)
    rate, relief = float(rng.uniform(0, 0.1)), float(rng.uniform(0, 0.1))
    rows = [
        (float(rng.uniform(0, 3_000)), float(rng.uniform(0, 3_000)), bool(i % 2))
        for i in range(60)
    ]
    duty, _ = results(year, {DUTY: rate, RELIEF: relief}, rows)
    expected = [
        (petrol + diesel) * (max(rate - relief, 0) if area else rate)
        for petrol, diesel, area in rows
    ]
    assert duty == pytest.approx(expected, rel=1e-4, abs=1e-3)
    assert min(duty) >= 0
