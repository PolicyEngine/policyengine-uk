"""Throwaway: 300 made-up homes with cars, for a comparison of two versions."""

import base64
import json
import random
import zlib

import pytest

try:
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    KNOWN = set(system.variables)
except ImportError:  # the same homes are drawn on a machine without the model
    KNOWN = None

YEARS = [2015, 2018, 2019, 2021, 2023, 2024, 2025, 2026]
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def ordinary(r, year):
    """A car with a certified figure, registered from 1987, no new input."""
    first = r.choice([1988, 1996, 2000, 2003, 2008, 2012, 2016, 2018, 2020, year])
    first = min(first, year)
    fuel = r.choice(["PETROL", "PETROL", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL"])
    if first >= 2012 and r.random() < 0.2:
        fuel = "ELECTRIC"
    return {
        "car_first_registration_date": f"{first}-{r.choice([5, 9, 11]):02d}-15",
        "car_fuel_type": fuel,
        "car_co2_emissions": 0
        if fuel == "ELECTRIC"
        else r.choice([48, 50, 51, 90, 99, 110, 121, 130, 150, 165, 186, 225, 226, 256]),
        "car_engine_size": r.choice([998, 1549, 1550, 1998]),
        "car_list_price": r.choice([15000, 28000, 40000, 40001, 50000, 50001, 62000]),
    }


def special(r, year):
    """A car, or an answer, that the change is for."""
    car = ordinary(r, year)
    kind = r.choice(
        ["historic", "no figure", "caravan", "taxi", "half", "exempt", "electric"]
        + ["earlier year"] * 3
    )
    if kind == "historic":
        first = year - 40 + r.choice([-12, -1, -1, 0, 1])
        car["car_first_registration_date"] = f"{first}-06-01"
        del car["car_co2_emissions"]
        car["car_fuel_type"] = "PETROL"
    elif kind == "no figure":
        car["car_has_no_emissions_certificate"] = True
    elif kind == "caravan":
        first = r.choice([2018, max(2021, year), year])
        car["car_first_registration_date"] = f"{min(first, year)}-06-01"
        car["car_is_motor_caravan"] = True
    elif kind == "taxi":
        car.update(
            car_first_registration_date=f"{max(2018, year - 2)}-06-01",
            car_fuel_type=r.choice(["ELECTRIC", "ALTERNATIVE_FUEL"]),
            car_list_price=62000,
            car_is_qualifying_taxi=True,
        )
        car["car_co2_emissions"] = 0 if car["car_fuel_type"] == "ELECTRIC" else 29
    elif kind == "half":
        car["pip_m_category"] = "STANDARD"
        answer = r.choice(["YES", "YES", None])
        if answer:
            car["car_ved_reduction"] = answer
    elif kind == "exempt":
        car["car_is_ved_exempt"] = True
    elif kind == "electric":
        car.update(
            car_first_registration_date=f"{max(2017, year - 2)}-06-01",
            car_fuel_type="ELECTRIC",
            car_co2_emissions=0,
        )
    return kind, car


def homes():
    r = random.Random(3340)
    drawn = []
    for i in range(300):
        new = i % 2 == 0
        year = r.choice(YEARS if new else YEARS[-3:])
        kinds, people = [], []
        for j in range(r.choice([1, 2, 2, 3])):
            person = {
                "age": r.choice([24, 38, 47, 70]) if j else r.choice([33, 52, 69]),
                "employment_income": r.choice([0, 0, 9000, 21000, 38000, 64000]),
                "self_employment_income": r.choice([0, 0, 0, -1300, 12000]),
            }
            if new and j == 0:
                kind, car = special(r, year)
            elif r.random() < 0.6:
                kind, car = "ordinary", ordinary(r, year)
            else:
                kind, car = "none", {}
            kinds.append(kind)
            people.append(person | car)
        child = r.random() < 0.3
        drawn.append(
            dict(
                new=new,
                year=year,
                nation=r.choice(NATIONS),
                kinds=kinds,
                people=people,
                child=child,
                couple=len(people) > 1 and r.random() < 0.7,
                rent=r.choice([0, 6000, 9600]),
            )
        )
    return drawn


def simulate(home, year):
    names = [f"p{j}" for j in range(len(home["people"]))]
    people = {
        n: {k: {year: v} for k, v in p.items() if k in KNOWN}
        for n, p in zip(names, home["people"])
    }
    first = names[:2] if home["couple"] else names[:1]
    units = {"one": list(first)} | {n: [n] for n in names if n not in first}
    if home["child"]:
        people["kid"] = {"age": {year: 8}}
        units["one"].append("kid")
    return Simulation(
        situation={
            "people": people,
            "benunits": {k: {"members": v} for k, v in units.items()},
            "households": {
                "home": {
                    "members": list(people),
                    "country": {year: home["nation"]},
                    "rent": {year: home["rent"]},
                }
            },
        }
    )


@pytest.mark.parametrize("part", range(4))
def test_homes(part):
    out = []
    for i, home in enumerate(homes()):
        if i % 4 != part:
            continue
        year = home["year"]
        sim = simulate(home, year)
        cars = sim.calculate("car_vehicle_excise_duty", year).tolist()
        row = [i, cars[: len(home["people"])]]
        for name in (
            "vehicle_excise_duty",
            "household_tax",
            "household_benefits",
            "household_net_income",
            "income_tax",
        ):
            row.append(round(float(sim.calculate(name, year).sum()), 2))
        out.append(row)
    text = base64.b85encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    lines = [f"@{part}:{k:03d}:{text[k * 300 : k * 300 + 300]}" for k in range(len(text) // 300 + 1)]
    pytest.fail("\n".join(lines), pytrace=False)


def test_points():
    """What the documentation says about points and totals."""
    car = {
        "age": 44,
        "car_first_registration_date": "2022-05-01",
        "car_engine_size": 1550,
        "car_list_price": 22000,
        "car_has_no_emissions_certificate": True,
    }
    lines = []
    for name, year, driver, partner in [
        ("points 2023, partner 2024", 2026, {"pip_m_points": {2023: 8}}, {2024: "ENHANCED"}),
        ("points 2024, partner 2024", 2026, {"pip_m_points": {2024: 8}}, {2024: "ENHANCED"}),
        ("points 2025, partner 2024", 2026, {"pip_m_points": {2025: 8}}, {2024: "ENHANCED"}),
        ("points 2023, partner 2026", 2026, {"pip_m_points": {2023: 8}}, {2026: "ENHANCED"}),
        ("points 2026, partner 2026", 2026, {"pip_m_points": {2026: 8}}, {2026: "ENHANCED"}),
        ("standard 2023, partner 2024", 2026, {"pip_m_category": {2023: "STANDARD"}}, {2024: "ENHANCED"}),
        ("own points 2023, own NONE 2024", 2026, {"pip_m_points": {2023: 8}, "pip_m_category": {2024: "NONE"}}, None),
        ("272 days, enhanced 2024", 2025, {"pip": {2025: 4006.17}, "pip_m_category": {2024: "ENHANCED"}}, None),
    ]:
        people = {
            "driver": {
                k: v if isinstance(v, dict) else {year: v}
                for k, v in (car | driver).items()
                if k in KNOWN
            }
        }
        if partner:
            people["partner"] = {"age": {year: 42}, "pip_m_category": partner}
        sim = Simulation(
            situation={
                "people": people,
                "benunits": {"b": {"members": list(people)}},
                "households": {"h": {"members": list(people), "country": {year: "ENGLAND"}}},
            }
        )
        lines.append(f"## {name}: {sim.calculate('car_vehicle_excise_duty', year).tolist()}")
    pytest.fail("\n".join(lines), pytrace=False)
