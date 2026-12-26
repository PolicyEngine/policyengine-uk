import pytest
def duty(y, c, ch=None):
    from policyengine_uk import Scenario, Simulation
    g = {"members": ["a"]}
    s = Simulation(situation={"people": {"a": {"age": {y: 40}, **{k: {y: v} for k, v in c.items()}}}, "benunits": {"b": g}, "households": {"h": g}}, scenario=Scenario(parameter_changes=ch) if ch else None)
    return float(s.calculate("vehicle_excise_duty", y)[0])
def test_all():
    H = "gov.dft.vehicle_excise_duty.historic_vehicle_cutoff"; L = []
    old = {"car_first_registration_date": "1990-05-01", "car_engine_size": 2000}
    for v in (None, 25, 25.0, 32.5):
        try: r = duty(2023, old, {H: {"2023": v}} if v else None)
        except Exception as e: r = repr(e)[:150]
        L.append(f"cutoff {v!r}: {r}")
    N = {"car_has_no_emissions_certificate": True}
    new = lambda y, **k: {"car_first_registration_date": f"{y}-05-01", "car_co2_emissions": 256, "car_engine_size": 1500, **k}
    for y in (2016, 2023, 2024, 2025, 2026, 2027): L.append(f"new 256 g {y}: {duty(y, new(y))} no certificate {duty(y, new(y) | N)}")
    dt = {"car_first_registration_date": "2022-06-01", "car_list_price": 60000}
    for y in (2022, 2023, 2024): L.append(f"60k registered June 2022, fuel left out {y}: {duty(y, dt)}, ELECTRIC {duty(y, dt | {'car_fuel_type': 'ELECTRIC'})}")
    L.append(f"built 1970 registered 1995 2000cc 2023: {duty(2023, old | {'car_first_registration_date': '1995-05-01'})}")
    pytest.fail("TABLE\n" + "\n".join(L), pytrace=False)
