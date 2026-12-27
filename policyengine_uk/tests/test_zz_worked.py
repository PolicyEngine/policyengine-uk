import pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.test_car_ved_reduction import MOTORIST


def test_description():
    lines = []
    for answer in ("UNKNOWN", "YES", "NO"):
        car = {k: {2026: v} for k, v in (MOTORIST | {"car_ved_reduction": answer}).items()}
        s = Simulation(
            situation={
                "people": {"a": car},
                "benunits": {"b": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "country": {2026: "NORTHERN_IRELAND"}}},
            }
        )
        lines.append(f"## {answer}: " + " ".join(f"{float(s.calculate(n, 2026).sum()):.2f}" for n in ("vehicle_excise_duty", "household_net_income", "universal_credit", "pip")))
    P = {"car_fuel_type": "PETROL"}
    for year, people in [
        (2019, [dict(P, age=45, car_first_registration_date="2010-05-01", car_co2_emissions=145), dict(age=45, car_first_registration_date="2017-06-01", car_fuel_type="ELECTRIC", car_list_price=60000)]),
        (2023, [dict(P, age=45, car_first_registration_date="2000-05-01", car_engine_size=1549), dict(age=45, car_first_registration_date="2023-05-01", car_fuel_type="ALTERNATIVE_FUEL", car_co2_emissions=170), dict(P, age=20, car_first_registration_date="2023-05-01", car_co2_emissions=256)]),
    ]:
        names = [f"p{i}" for i in range(len(people))]
        s = Simulation(
            situation={
                "people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
                "benunits": {n: {"members": [n]} for n in names},
                "households": {"h": {"members": names}},
            }
        )
        lines.append(f"## {year}: {s.calculate('car_vehicle_excise_duty', year).tolist()}")
    pytest.fail("\n".join(lines), pytrace=False)
