import base64, json, random, zlib
import pytest
from policyengine_uk import Simulation


@pytest.mark.parametrize("y", range(2015, 2031))
def test_plain(y):
    r = random.Random(f"plain-{y}")
    P = {}
    for i in range(400):
        a = r.choice([1950, 1985, 2001, 2006, 2017, 2017, 2020, y, y, y])
        P[f"p{i}"] = dict(age=r.choice([19, 44, 71]), car_first_registration_date=f"{a}-{r.randrange(1, 13):02d}-{r.randrange(1, 29):02d}", car_engine_size=r.choice([0, 1549, 1550, 2300]),
            car_fuel_type=r.choice(["PETROL", "DIESEL_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC"]), car_co2_emissions=r.choice([-1, -1, 0, 0, 50, 95, 131, 200, 226, 256]),
            car_list_price=r.choice([0, 40000, 40001, 50000, 50001, 90000]), car_is_qualifying_taxi=r.random() < .1, car_is_ved_exempt=r.random() < .05, car_ved_reduction=r.choice(["UNKNOWN", "UNKNOWN", "YES", "NO"]))
    P = {n: {k: {y: v} for k, v in row.items()} for n, row in P.items()}
    names = list(P)
    g = {f"g{i}": {"members": names[i:i + 2]} for i in range(0, 400, 2)}
    s = Simulation(situation=dict(people=P, benunits=g, households={k: dict(v, country={y: r.choice(["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])}) for k, v in g.items()}))
    out = [round(float(v), 4) for v in s.calculate("car_vehicle_excise_duty", y)]
    raise AssertionError(f"DATA {y} " + base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode() + " END")
