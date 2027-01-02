import random

LEVELS = ["NONE", "STANDARD", "ENHANCED"]
POINTS = [0, 0, 4, 7, 8, 11, 12, 14]


def person(r, years, scottish, old):
    """One adult's entries. Half the Scottish ones have a category and newer points."""
    facts = {"age": {years[-1]: r.randint(72, 80) if old else r.randint(20, 60)}}
    facts["employment_income"] = {years[-1]: r.choice([0, 0, 6000, 18000, 32000])}
    for c, adp in [("dl", "adp_daily_living_category"), ("m", "adp_mobility_category")]:
        if r.random() < 0.25:
            continue
        cats, pts, pip, acts = {}, {}, {}, {}
        if scottish:
            for y in years[:-1] if r.random() < 0.7 else years:
                if r.random() < 0.6:
                    cats[y] = r.choice(LEVELS)
        for y in years:
            if r.random() < 0.45:
                pts[y] = r.choice(POINTS)
            if r.random() < (0.12 if scottish else 0.3):
                pip[y] = r.choice(LEVELS)
            if r.random() < 0.05:
                acts[y] = r.choice(POINTS)
        for name, by_year in [
            (adp, cats),
            (f"pip_{c}_points", pts),
            (f"pip_{c}_category", pip),
            (f"pip_{c}_activity_points", acts),
        ]:
            if by_year:
                facts[name] = by_year
    if r.random() < 0.7:
        car = {
            "car_first_registration_date": f"{r.choice([1999, 2008, years[-1] - 3, years[-1]])}-05-01",
            "car_fuel_type": r.choice(["PETROL", "ELECTRIC", "DIESEL_NON_RDE2"]),
            "car_list_price": r.choice([22000, 45000, 60000]),
            "car_engine_size": r.choice([1549, 1550]),
            "car_co2_emissions": r.choice([0, 120, 256]),
            "car_has_no_emissions_certificate": r.random() < 0.3,
            "car_is_qualifying_taxi": r.random() < 0.15,
        }
        if r.random() < 0.3:
            car["car_ved_reduction"] = r.choice(["YES", "NO"])
        facts.update({k: {years[-1]: v} for k, v in car.items()})
    return facts


def home(i):
    r = random.Random(4141000 + i)
    scottish = i % 4 != 3  # a quarter in the other nations
    year = r.randint(2022, 2027) if scottish else r.randint(2015, 2027)
    years = [y for y in range(year - 2, year + 1) if y >= 2015]
    region = "SCOTLAND" if scottish else r.choice(["LONDON", "WALES", "NORTHERN_IRELAND"])
    regions = {years[0]: region}
    if scottish and r.random() < 0.15:
        regions = {y: r.choice(["SCOTLAND", "NORTH_EAST"]) for y in years}
    old = r.random() < 0.2
    people = {"a": person(r, years, scottish, old)}
    if r.random() < 0.6:
        people["b"] = person(r, years, scottish, old) if r.random() < 0.7 else {
            "age": {year: 45}
        }
    adults = list(people)
    if scottish:
        for a in adults:
            people[a]["has_transferred_to_adp"] = {year: r.random() < 0.8}
    children = []
    if r.random() < 0.34:
        for n in range(r.randint(1, 3)):
            people[f"c{n}"] = {"age": {year: r.randint(1, 14)}}
            children.append(f"c{n}")
    units = {"u": {"members": adults + children}}
    if len(adults) == 2 and r.random() < 0.3:
        units = {"u": {"members": ["a"] + children}, "v": {"members": ["b"]}}
    for u in units.values():
        u["would_claim_uc"] = {year: True}
    house = {"members": list(people), "region": regions}
    if r.random() < 0.6:
        units["u"]["benunit_rent"] = {year: r.choice([5200, 7800])}
        house["tenure_type"] = {year: "RENT_PRIVATELY"}
    return year, adults, {"people": people, "benunits": units, "households": {"h": house}}


# END GENERATOR
import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation

NAMES = (
    "pip_dl pip_m adp_daily_living adp_mobility car_vehicle_excise_duty "
    "universal_credit housing_benefit pension_credit council_tax_benefit "
    "household_benefits household_tax household_net_income"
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
        out.append(f"{i}:{h}:{who}:{float(values['household_net_income'][0]):.0f}")
    lines = [""]
    for o in out:
        if len(lines[-1]) + len(o) > 340:
            lines.append("")
        lines[-1] += " " + o
    raise AssertionError("x\n" + "\n".join("DIAG" + l for l in lines))
