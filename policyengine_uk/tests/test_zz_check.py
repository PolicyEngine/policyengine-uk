import pytest


def test_doc_claims():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    base = dict(
        age=44, car_first_registration_date="2022-05-01", car_fuel_type="PETROL",
        car_list_price=22000, car_engine_size=1550, car_has_no_emissions_certificate=True,
    )
    res = []

    def run(name, driver, partner, year=2026, nation="ENGLAND"):
        ps = {"d": {k: {2022: v} if k != "age" else {year: v} for k, v in base.items()} | driver, "q": {"age": {year: 42}} | partner}
        ps = {n: {k: v for k, v in p.items() if k in system.variables} for n, p in ps.items()}
        s = Simulation(situation={"people": ps, "benunits": {"b": {"members": ["d", "q"]}},
            "households": {"h": {"members": ["d", "q"], "country": {year: nation}}}})
        res.append(f"@@ {name}: {s.calculate('car_vehicle_excise_duty', year).tolist()} mcat {[str(x) for x in s.calculate('pip_m_category', year)]}")

    A = {"pip_m": {2024: 1500.0}}
    run("amount 2024 alone", A, {})
    run("amount 2024, partner amount 2025", A, {"pip_m": {2025: 1500.0}})
    run("amount 2026, partner amount 2026", {"pip_m": {2026: 1500.0}}, {"pip_m": {2026: 4000.0}})
    run("amount 2026, partner category 2026", {"pip_m": {2026: 1500.0}}, {"pip_m_category": {2026: "ENHANCED"}})
    run("points 2024 other household effect none", {"pip_m_points": {2024: 8}}, {})
    run("England 2025 of issue 3786", {"pip_m_points": {2023: 8}, "car_first_registration_date": {2025: "2025-05-01"}, "car_engine_size": {2025: 1549}, "car_co2_emissions": {2025: 50}, "car_list_price": {2025: 22000}, "car_fuel_type": {2025: "PETROL"}, "car_has_no_emissions_certificate": {2025: True}}, {"pip_m_category": {2024: "ENHANCED"}}, 2025)
    pytest.fail("\n".join(res), pytrace=False)
