import base64, zlib
import json
from policyengine_uk import Simulation

BASE = dict(age=44, car_first_registration_date="2022-05-01", car_fuel_type="PETROL", car_list_price=22000, car_engine_size=1550, car_has_no_emissions_certificate=True)
ELEC = dict(BASE, car_fuel_type="ELECTRIC", car_engine_size=0)
FIG = dict(BASE, car_has_no_emissions_certificate=False)
W = 52
# name: (year, nation, people)
CASES = {
    "pair_total_and_m": (2026, "ENGLAND", [dict(BASE, pip=W * 30.30), dict(BASE, pip_m=W * 30.30)]),
    "driver_m_other_total": (2026, "ENGLAND", [dict(BASE, pip_m=W * 30.30), dict(age=44, pip=W * 114.60, pip_dl=W * 114.60)]),
    "driver_m_other_dl_total": (2026, "ENGLAND", [dict(BASE, pip_m=W * 30.30), dict(age=44, pip=0)]),
    "driver_adp_m_other_adp_total": (2026, "SCOTLAND", [dict(BASE, adp_mobility=W * 30.30), dict(age=44, adult_disability_payment=W * 114.60, adp_daily_living=W * 114.60)]),
    "driver_adp_m_other_pip_total0": (2026, "SCOTLAND", [dict(BASE, adp_mobility=W * 30.30), dict(age=44, pip=0)]),
    "driver_cat_other_total": (2026, "ENGLAND", [dict(BASE, pip_m_category="STANDARD"), dict(age=44, pip=W * 114.60, pip_dl=W * 114.60)]),
    "driver_points_other_total": (2026, "ENGLAND", [dict(BASE, pip_m_points=9), dict(age=44, pip=W * 114.60, pip_dl=W * 114.60)]),
    "scot_points": (2026, "SCOTLAND", [dict(BASE, pip_m_points=9)]),
    "eng_points": (2026, "ENGLAND", [dict(BASE, pip_m_points=9)]),
    "56wk_stale": (2026, "ENGLAND", [dict(BASE, pip=56 * (30.30 + 114.60), pip_m_category={2024: "ENHANCED"}, pip_dl_category={2024: "STANDARD"})]),
    "caravan_noengine": (2026, "ENGLAND", [dict(FIG, car_is_motor_caravan=True, car_co2_emissions=256, car_engine_size=0)]),
    "review1": (2026, "ENGLAND", [dict(ELEC, car_first_registration_date="2026-05-01")]),
    "review2": (2026, "ENGLAND", [dict(ELEC, car_first_registration_date="2010-05-01")]),
    "review3": (2026, "ENGLAND", [ELEC]),
    "review4": (2026, "ENGLAND", [dict(ELEC, car_first_registration_date="2025-05-01", car_list_price=60000)]),
    "review_caravan": (2026, "ENGLAND", [dict(ELEC, car_first_registration_date="2026-05-01", car_is_motor_caravan=True)]),
    "review_petrol1549": (2026, "ENGLAND", [dict(BASE, car_first_registration_date="2026-05-01", car_engine_size=1549)]),
    "review_petrol1550": (2026, "ENGLAND", [dict(BASE, car_first_registration_date="2026-05-01")]),
    "transfer_m": (2026, "SCOTLAND", [dict(BASE, pip_m_category={2022: "ENHANCED"}, has_transferred_to_adp=True, adp_mobility=1575.60)]),
    "transfer_total": (2026, "SCOTLAND", [dict(BASE, pip_m_category={2022: "ENHANCED"}, has_transferred_to_adp=True, adult_disability_payment=1575.60)]),
    "transfer_yes": (2026, "SCOTLAND", [dict(BASE, car_ved_reduction="YES", pip_m_category={2022: "ENHANCED"}, has_transferred_to_adp=True, adp_mobility=1575.60)]),
    "neg_and_pos": (2026, "SCOTLAND", [dict(BASE, pip=0, pip_dl=W * 76.7, adp_mobility=1575.60)]),
    "worked1": (2019, "ENGLAND", [dict(FIG, car_first_registration_date="2010-05-01", car_co2_emissions=145), dict(ELEC, car_first_registration_date="2017-06-01", car_list_price=60000, car_has_no_emissions_certificate=False)]),
    "worked2": (2023, "ENGLAND", [dict(FIG, car_first_registration_date="2000-05-01", car_engine_size=1549), dict(FIG, car_first_registration_date="2023-05-01", car_fuel_type="ALTERNATIVE_FUEL", car_co2_emissions=170), dict(FIG, car_first_registration_date="2023-05-01", car_co2_emissions=256)]),
    "fault5690": (2026, "ENGLAND", [dict(BASE, car_first_registration_date="2026-05-01", car_engine_size=1500, car_co2_emissions=256)]),
    "fault5690caravan": (2026, "ENGLAND", [dict(FIG, car_first_registration_date="2026-05-01", car_engine_size=1500, car_co2_emissions=256, car_is_motor_caravan=True)]),
    "lim_offroad": (2023, "ENGLAND", [dict(FIG, car_first_registration_date="2010-05-01", car_co2_emissions=260)]),
    "lim_ev_omitted": (2023, "ENGLAND", [dict(FIG, car_first_registration_date="2022-05-01", car_list_price=60000)]),
    "lim_ev_zero_nofig": (2023, "ENGLAND", [dict(BASE, car_engine_size=0, car_co2_emissions=0)]),
    "lim_nominee": (2026, "ENGLAND", [BASE]),
    "lim_caravan": (2023, "ENGLAND", [dict(FIG, car_first_registration_date="2023-05-01", car_co2_emissions=256, car_engine_size=2300)]),
    "lim_taxi": (2023, "ENGLAND", [dict(FIG, car_fuel_type="ALTERNATIVE_FUEL", car_co2_emissions=90, car_list_price=60000)]),
    "lim_ze_alt": (2023, "ENGLAND", [dict(FIG, car_fuel_type="ALTERNATIVE_FUEL", car_list_price=60000)]),
    "lim_ze_alt0": (2023, "ENGLAND", [dict(FIG, car_fuel_type="ALTERNATIVE_FUEL", car_list_price=60000, car_co2_emissions=0)]),
    "dieselmissing2024": (2024, "ENGLAND", [dict(FIG, car_first_registration_date="2024-05-01", car_fuel_type="DIESEL_NON_RDE2")]),
    "dieselmissing2025": (2025, "ENGLAND", [dict(FIG, car_first_registration_date="2025-05-01", car_fuel_type="DIESEL_NON_RDE2")]),
    "ni_unanswered": (2026, "NORTHERN_IRELAND", [dict(BASE, pip_m_category="STANDARD")]),
    "ni_yes": (2026, "NORTHERN_IRELAND", [dict(BASE, pip_m_category="STANDARD", car_ved_reduction="YES")]),
    "ni_no": (2026, "NORTHERN_IRELAND", [dict(BASE, pip_m_category="STANDARD", car_ved_reduction="NO")]),
}

KNOWN = Simulation(situation={"people": {"a": {"age": {2026: 40}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}).tax_benefit_system.variables


def test_claims():
    out = {}
    for name, (y, nation, people) in CASES.items():
        P = {f"p{i}": {k: v if isinstance(v, dict) else {y: v} for k, v in row.items() if k in KNOWN} for i, row in enumerate(people)}
        s = Simulation(situation=dict(people=P, benunits={f"b{i}": {"members": [n]} for i, n in enumerate(P)}, households={"h": {"members": list(P), "country": {y: nation}}}))
        out[name] = [round(float(v), 2) for v in s.calculate("car_vehicle_excise_duty", y)]
        if "pair" in name or "driver" in name:
            out[name] += [[round(float(v), 2) for v in s.calculate(x, y)] for x in ("pip", "pip_m", "adult_disability_payment", "adp_mobility")]
        if name[:3] == "ni_":
            out[name].append(round(float(s.calculate("household_net_income", y)[0]), 2))
    raise AssertionError("DATA claims " + base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode() + " END")
