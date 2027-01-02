import pytest

from policyengine_uk import Simulation

E, S, N = "ENHANCED", "STANDARD", "NONE"
DLC, MC, DLP, MP = "adp_daily_living_category", "adp_mobility_category", "pip_dl_points", "pip_m_points"
CAR = dict(car_first_registration_date="2022-05-01", car_fuel_type="PETROL", car_list_price=22000, car_engine_size=1550, car_has_no_emissions_certificate=True)
TAXI = dict(car_first_registration_date="2022-05-01", car_fuel_type="PETROL", car_list_price=60000, car_co2_emissions=120, car_is_qualifying_taxi=True)
HOMES = {
    "issue1": ("SCOTLAND", 40, {DLC: {2025: E}, DLP: {2026: 0}}),
    "issue2": ("SCOTLAND", 40, {DLC: {2025: E}, MC: {2025: E}, DLP: {2026: 0}, MP: {2026: 0}}),
    "issue3": ("SCOTLAND", 40, {MC: {2025: E}, MP: {2026: 8}}),
    "linked72": ("SCOTLAND", 72, {DLC: {2024: E, 2025: N}, MC: {2024: E, 2025: N}, DLP: {2026: 12}, MP: {2026: 12}}),
    "other72": ("SCOTLAND", 72, {DLC: {2025: N}, MC: {2025: E}, DLP: {2026: 12}}),
    "none72": ("SCOTLAND", 72, {DLC: {2025: N}, MC: {2025: N}, DLP: {2026: 12}, MP: {2026: 12}}),
    "none72eng": ("LONDON", 72, {"pip_dl_category": {2025: N}, "pip_m_category": {2025: N}, DLP: {2026: 12}, MP: {2026: 12}}),
    "zero_std_car": ("SCOTLAND", 40, {MC: {2025: S}, MP: {2026: 0}, **CAR}),
    "zero_std_car_eng": ("LONDON", 40, {"pip_m_category": {2025: S}, MP: {2026: 0}, **CAR}),
    "std_12_car": ("SCOTLAND", 40, {MC: {2025: S}, MP: {2026: 12}, **CAR}),
    "std_12_car_eng": ("LONDON", 40, {"pip_m_category": {2025: S}, MP: {2026: 12}, **CAR}),
    "enh_8_car": ("SCOTLAND", 40, {MC: {2025: E}, MP: {2026: 8}, **CAR}),
    "enh_8_car_eng": ("LONDON", 40, {"pip_m_category": {2025: E}, MP: {2026: 8}, **CAR}),
    "enh_8_taxi": ("SCOTLAND", 40, {MC: {2025: E}, MP: {2026: 8}, **TAXI}),
    "enh_8_taxi_eng": ("LONDON", 40, {"pip_m_category": {2025: E}, MP: {2026: 8}, **TAXI}),
}


def test_homes():
    out = []
    for name, (region, age, facts) in HOMES.items():
        person = {"age": {2026: age}, **{k: v if isinstance(v, dict) else {2026: v} for k, v in facts.items()}}
        m = {"members": ["p"]}
        sim = Simulation(situation={"people": {"p": person}, "benunits": {"u": m}, "households": {"h": {**m, "region": {2024: region}}}})
        got = [f"{float(sim.calculate(v, 2026)[0]):.2f}" for v in ("pip_dl", "pip_m", "adp_daily_living", "adp_mobility", "adult_disability_payment", "car_vehicle_excise_duty")]
        out.append(f"DIAG {name} {' '.join(got)}")
    raise AssertionError("x\n" + "\n".join(out))
