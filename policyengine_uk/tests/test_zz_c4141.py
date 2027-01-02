import random

LEVELS = ["NONE", "STANDARD", "ENHANCED"]


def home(i):
    """Scottish drivers with a mobility category and points, no answer on the car."""
    r = random.Random(900000 + i)
    year = r.randint(2022, 2027)
    years = [year - 2, year - 1, year]
    people = {}
    for p in ["a", "b"][: r.choice([1, 2, 2])]:
        old = r.random() < 0.2
        f = {"age": {year: r.randint(72, 80) if old else r.randint(20, 60)}}
        f["has_transferred_to_adp"] = {year: True}
        cats = {y: r.choice(LEVELS) for y in years[:-1] if r.random() < 0.6}
        if p == "b" and r.random() < 0.3:
            cats[year] = r.choice(LEVELS)
        pts = {y: r.choice([0, 7, 8, 11, 12, 14]) for y in years if r.random() < 0.5}
        pip = {y: r.choice(LEVELS) for y in years if r.random() < (0.1 if p == "a" else 0.3)}
        for name, by_year in [("adp_mobility_category", cats), ("pip_m_points", pts), ("pip_m_category", pip)]:
            if by_year:
                f[name] = by_year
        if p == "a" or r.random() < 0.5:
            car = {
                "car_first_registration_date": f"{r.choice([1999, 2008, year - 3, year])}-05-01",
                "car_fuel_type": r.choice(["PETROL", "ELECTRIC", "DIESEL_NON_RDE2"]),
                "car_list_price": r.choice([22000, 60000]),
                "car_engine_size": r.choice([1549, 1550]),
                "car_co2_emissions": r.choice([0, 120, 256]),
                "car_has_no_emissions_certificate": r.random() < 0.3,
                "car_is_qualifying_taxi": r.random() < 0.15,
            }
            f.update({k: {year: v} for k, v in car.items()})
        people[p] = f
    m = {"members": list(people)}
    return year, list(people), {
        "people": people,
        "benunits": {"u": m},
        "households": {"h": {**m, "region": {years[0]: "SCOTLAND"}}},
    }


# END GENERATOR
import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

NAMES = (
    "pip_dl pip_m adp_daily_living adp_mobility car_vehicle_excise_duty "
    "vehicle_excise_duty"
).split()
RATES = {}


def code(amount, name):
    return "n" if amount == 0 else f"{amount:.2f}"


@pytest.mark.parametrize("part", range(8))
def test_diag(part):
    out = []
    for i in range(part * 45, part * 45 + 45):
        year, adults, situation = home(i)
        try:
            sim = Simulation(situation=situation)
            values = {n: np.asarray(sim.calculate(n, year)) for n in NAMES}
        except Exception as e:
            out.append(f"{i}:ERR {type(e).__name__} {str(e)[:60]}")
            continue
        h = hashlib.sha1(b"".join(v.tobytes() for v in values.values())).hexdigest()[:6]
        who = "|".join(
            ",".join(
                f"{float(values[n][k]):.0f}"
                for n in ("pip_dl", "pip_m", "adp_daily_living", "adp_mobility", "car_vehicle_excise_duty")
            )
            for k in range(len(adults))
        )
        out.append(f"{i}:{h}:{who}:{float(values['vehicle_excise_duty'][0]):.0f}")
    lines = [""]
    for o in out:
        if len(lines[-1]) + len(o) > 340:
            lines.append("")
        lines[-1] += " " + o
    raise AssertionError("x\n" + "\n".join("DIAG" + l for l in lines))
