from policyengine_uk.tests.test_car_ved_reduction import NO_CATEGORY, duty


def test_case():
    old = {"pip_m_category": {2023: "ENHANCED"}, "pip": 272 / 7 * (29.2 + 73.9)}
    out = [duty(2025, {"driver": NO_CATEGORY | old | extra}, "ENGLAND") for extra in ({}, {"car_ved_reduction": "YES"}, {"pip_m_category": {2025: "STANDARD"}})]
    diesel = {"age": 40, "car_first_registration_date": "{}-05-01", "car_fuel_type": "DIESEL_NON_RDE2"}
    out += [duty(y, {"d": diesel | {"car_first_registration_date": f"{y}-05-01"} | e}, "ENGLAND") for y in (2024, 2025, 2026) for e in ({}, {"car_co2_emissions": 0})]
    raise AssertionError(f"CASE {out}")
