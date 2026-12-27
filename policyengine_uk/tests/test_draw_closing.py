import random
from datetime import date, timedelta
ROUTES = [
    "none", "category", "m_amount", "total_only", "total_and_dl", "adp_m", "adp_total",
    "adp_total_and_dl", "old_cat", "old_cat_m", "old_cat_total", "transfer_m",
    "transfer_total", "transfer_total_and_dl", "scot_then_pip",
]
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
PER = 16
def day(r, a, b):
    return a + timedelta(days=r.randrange((b - a).days + 1))
def make_car(r, year):
    end = date(year + 1, 3, 31)
    k = r.random()
    if k < 0.06: reg = day(r, date(1960, 1, 1), date(1990, 12, 31))
    elif k < 0.16: reg = day(r, date(1991, 1, 1), date(2001, 2, 28))
    elif k < 0.20: reg = r.choice([date(2001, 2, 28), date(2001, 3, 1), date(2006, 3, 22), date(2006, 3, 23), date(2017, 3, 31), date(2017, 4, 1), date(2020, 3, 11), date(2020, 3, 12), date(2025, 3, 31), date(2025, 4, 1)])
    elif k < 0.38: reg = day(r, date(2001, 3, 1), min(end, date(2017, 3, 31)))
    elif k < 0.62: reg = day(r, date(year, 4, 1), end)
    else: reg = day(r, max(date(2001, 3, 1), date(year - 6, 4, 1)), end)
    if reg > end: reg = day(r, date(year, 4, 1), end)
    fuel = r.choice(["PETROL", "PETROL", "DIESEL_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC", "ELECTRIC", "ELECTRIC"])
    if reg < date(2001, 3, 1) and r.random() < 0.8: fuel = "PETROL"
    electric = fuel == "ELECTRIC"
    co2 = 0 if electric else r.choice([1, 50, 51, 75, 76, 90, 91, 100, 101, 110, 111, 120, 121, 130, 131, 150, 151, 165, 166, 175, 186, 200, 201, 225, 226, 255, 256, r.randrange(40, 320)])
    c = dict(reg=reg.isoformat(), fuel=fuel, co2=co2, engine=0 if electric else r.choice([999, 1549, 1550, 1996, 2300]),
        price=r.choice([9_000, 22_000, 39_999, 40_000, 40_001, 45_000, 50_000, 50_001, 60_000, 90_000]),
        nofig=reg >= date(2001, 3, 1) and r.random() < (0.45 if electric else 0.15),
        caravan=reg >= date(2001, 3, 1) and r.random() < 0.10,
        taxi=reg >= date(2017, 4, 1) and co2 <= 50 and r.random() < 0.12,
        how=r.choice(["fuel", "fuel", "zero", "both"]) if electric else "fuel")
    return c
def make(year, route):
    """homes: list of dict(nation, kind, people=[dict(age, car, m, d, qualifies, answer, income...)])"""
    r = random.Random(f"closing {year} {route} 77")
    homes = []
    for i in range(PER):
        nation = NATIONS[i % 4]
        if route.startswith(("adp", "transfer")): nation = "SCOTLAND" if i % 8 else "ENGLAND"
        kind = r.choice(["single", "couple", "couple", "grown child", "two families", "pensioners"])
        ages = dict([("single", [44]), ("couple", [41, 38]), ("grown child", [55, 52, 21]), ("two families", [47, 45, 33]), ("pensioners", [70, 71])])[kind]
        people = []
        for n, age in enumerate(ages):
            has = r.random() < (0.85 if n < 2 else 0.6)
            m = d = 0
            if route != "none" and (n == 0 or r.random() < 0.35):
                m = r.choice([0, 1, 1, 1, 2]); d = r.choice([0, 0, 1, 2])
            people.append(dict(age=age, car=make_car(r, year) if has else None, m=m, d=d, q=r.random() < 0.6,
                answered=r.random() < 0.3, old_m=r.choice([0, 1, 2, 2]), old_d=r.choice([0, 1, 2]),
                income=r.choice([0, 9_000, 24_000, 61_000, 130_000]), loss=r.choice([0, 0, -5_000]), savings=r.choice([0, 0, 3_000])))
        homes.append(dict(nation=nation, kind=kind, people=people))
    return homes
import base64, json, zlib
import pytest
from policyengine_uk import Simulation

CAT = ["NONE", "STANDARD", "ENHANCED"]
RATE = {}


def build(year, route, system):
    pip = system.parameters.gov.dwp.pip
    f = lambda node: float(node(f"{year}-06-01")) * 52
    M = [0, f(pip.mobility.standard), f(pip.mobility.enhanced)]
    DL = [0, f(pip.daily_living.standard), f(pip.daily_living.enhanced)]
    known = system.variables
    homes = make(year, route)
    people, benunits, households = {}, {}, {}
    for h, home in enumerate(homes):
        names = []
        for n, x in enumerate(home["people"]):
            name = f"h{h}p{n}"
            names.append(name)
            c = x["car"]
            row = {"age": {year: x["age"]}, "employment_income": {year: 0 if x["age"] > 66 else x["income"]},
                   "self_employment_income": {year: x["loss"]}, "savings_interest_income": {year: x["savings"]},
                   "private_pension_income": {year: x["income"] / 4 if x["age"] > 66 else 0}}
            car = dict(car_first_registration_date="9999-01-01", car_fuel_type="PETROL", car_co2_emissions=-1,
                car_engine_size=0, car_list_price=0, car_has_no_emissions_certificate=False, car_is_motor_caravan=False,
                car_is_qualifying_taxi=False, car_is_ved_exempt=False, car_ved_reduction="UNKNOWN")
            if c:
                car.update(car_first_registration_date=c["reg"], car_engine_size=c["engine"], car_list_price=c["price"],
                    car_has_no_emissions_certificate=c["nofig"], car_is_motor_caravan=c["caravan"], car_is_qualifying_taxi=c["taxi"],
                    car_fuel_type=c["fuel"] if c["how"] != "zero" else "PETROL",
                    car_co2_emissions=c["co2"] if (not c["nofig"] and c["how"] != "fuel") or c["how"] in ("zero", "both") or (not c["nofig"] and c["fuel"] != "ELECTRIC") else -1)
                car["car_is_ved_exempt"] = x["m"] == 2 and x["q"]
                if x["answered"]:
                    car["car_ved_reduction"] = "YES" if x["m"] == 1 and x["q"] else "NO"
            row.update({k: {year: v} for k, v in car.items() if k in known})
            m, d, om, od = x["m"], x["d"], x["old_m"], x["old_d"]
            earlier = year - 2
            old = {"pip_m_category": {earlier: CAT[om]}, "pip_dl_category": {earlier: CAT[od]}}
            now = lambda **k: {a: {year: b} for a, b in k.items()}
            scot = home["nation"] == "SCOTLAND"
            total = M[m] + DL[d]
            row.update({
                "none": lambda: {},
                "category": lambda: now(pip_m_category=CAT[0 if scot else m], pip_dl_category=CAT[0 if scot else d], adp_mobility_category=CAT[m if scot else 0], adp_daily_living_category=CAT[d if scot else 0], has_transferred_to_adp=scot),
                "m_amount": lambda: now(pip_m=M[m]),
                "total_only": lambda: now(pip=total),
                "total_and_dl": lambda: now(pip=total, pip_dl=DL[d]),
                "adp_m": lambda: now(adp_mobility=M[m]),
                "adp_total": lambda: now(adult_disability_payment=total),
                "adp_total_and_dl": lambda: now(adult_disability_payment=total, adp_daily_living=DL[d]),
                "old_cat": lambda: {"pip_m_category": {earlier: CAT[m]}, "pip_dl_category": {earlier: CAT[d]}, **now(has_transferred_to_adp=scot)},
                "old_cat_m": lambda: old | now(pip_m=M[m]),
                "old_cat_total": lambda: old | now(pip=total),
                "transfer_m": lambda: old | now(has_transferred_to_adp=True, adp_mobility=M[m]),
                "transfer_total": lambda: old | now(has_transferred_to_adp=True, adult_disability_payment=total),
                "transfer_total_and_dl": lambda: old | now(has_transferred_to_adp=True, adult_disability_payment=total, adp_daily_living=DL[d]),
                "scot_then_pip": lambda: {"adp_mobility_category": {earlier: CAT[om]}, "adp_daily_living_category": {earlier: CAT[od]}, **now(pip=total)},
            }[route]())
            people[name] = row
        groups = [names] if home["kind"] in ("single", "couple", "pensioners") else [names[:2], names[2:]]
        for g, members in enumerate(groups):
            benunits[f"h{h}b{g}"] = {"members": members}
        households[f"h{h}"] = {"members": names, "country": {y: home["nation"] for y in (year - 2, year)}}
    return {"people": people, "benunits": benunits, "households": households}


SYSTEM = Simulation(situation={"people": {"a": {"age": {2026: 40}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}).tax_benefit_system
EXTRA = ["household_net_income", "household_tax", "gov_tax", "gov_balance", "income_tax", "household_benefits", "universal_credit", "pension_credit", "vehicle_excise_duty"]


@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    out = {}
    for route in ROUTES:
        s = Simulation(situation=build(year, route, SYSTEM))
        out[route] = [round(float(v), 2) for v in s.calculate("car_vehicle_excise_duty", year)]
        if route in ("none", "category", "transfer_total"):
            for v in EXTRA:
                out[f"{route}:{v}"] = [round(float(x), 2) for x in s.calculate(v, year, map_to="household")]
    raise AssertionError(f"DATA {year} " + base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode() + " END")
