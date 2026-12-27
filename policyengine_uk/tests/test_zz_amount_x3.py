"""Throwaway reader table, not for merging."""
import pytest

from policyengine_uk import Simulation

UN = dict(car_first_registration_date="2022-05-01", car_has_no_emissions_certificate=True)
CARS = {
    "uncertified 1550": UN,
    "uncertified 1549": dict(UN, car_engine_size=1549),
    "certified 140": dict(car_first_registration_date="2022-05-01", car_co2_emissions=140),
    "new non-RDE2 diesel, no figure": dict(car_first_registration_date=None, car_fuel_type="DIESEL_NON_RDE2"),
    "1960 car": dict(car_first_registration_date="1960-05-01"),
}
AWARDS = {
    "none": {},
    "category STANDARD": dict(pip_m_category="STANDARD"),
    "category ENHANCED": dict(pip_m_category="ENHANCED"),
    "pip_m 1575.60": dict(pip_m=1575.60),
    "pip 1575.60": dict(pip=1575.60),
    "pip_dl 3988.40": dict(pip_dl=3988.40),
    "pip_dl_category STANDARD": dict(pip_dl_category="STANDARD"),
    "adp_mobility 1575.60": dict(adp_mobility=1575.60),
    "adult_disability_payment 1575.60": dict(adult_disability_payment=1575.60),
    "Scotland PIP category ENHANCED": dict(pip_m_category="ENHANCED"),
}


def test_amounts():
    rows = []
    for a, award in AWARDS.items():
        for y in (2023, 2024, 2026):
            out = []
            for c in CARS.values():
                p = dict(age=44, car_engine_size=1550, car_list_price=22000, **award)
                p.update(c)
                p["car_first_registration_date"] = p["car_first_registration_date"] or f"{y}-05-01"
                place = "SCOTLAND" if a[:2] in ("ad", "Sc") else "NORTHERN_IRELAND"
                s = Simulation(situation=dict(people={"a": {k: {y: v} for k, v in p.items()}}, benunits={"b": {"members": ["a"]}}, households={"h": {"members": ["a"], "country": {y: place}}}))
                out.append(round(float(s.calculate("car_vehicle_excise_duty", y)[0]), 2))
            rows.append(f"A {a} | {y} | {out}")
    pytest.fail("cars: " + ", ".join(CARS) + "\n" + "\n".join(rows))
