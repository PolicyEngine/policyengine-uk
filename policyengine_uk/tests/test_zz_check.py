"""Throwaway: made-up homes with cars, for a comparison of two versions."""

import base64
import json
import random
import warnings
import zlib

import numpy as np
import pytest

YEARS = [2015, 2019, 2020, 2022, 2024, 2025, 2026]
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
DATES = (
    "1979-12-31 1980-01-01 1983-12-31 1984-01-01 1985-12-31 1986-01-01 1998-06-01 "
    "2001-02-28 2001-03-01 2004-02-10 2006-03-22 2006-03-23 2009-07-01 2013-11-05 "
    "2017-03-31 2017-04-01 2018-02-03 2020-03-11 2020-03-12 2021-06-30 2023-10-10 "
    "2025-03-31 2025-04-01 2026-05-02"
).split()
CO2 = [1, 50, 51, 75, 76, 90, 100, 101, 110, 111, 120, 121, 130, 131, 140, 141, 150]
CO2 += [151, 165, 166, 170, 171, 175, 176, 185, 186, 190, 191, 200, 201, 225, 226]
CO2 += [255, 256]


def car(r, year):
    recent = [f"{year}-0{r.choice([4, 9])}-01", f"{year + 1}-03-31", f"{year - 1}-08-01"]
    first = r.choice([d for d in DATES if d <= f"{year + 1}-03-31"] + recent * 2)
    fuel = r.choice(["PETROL"] * 3 + ["DIESEL_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC"])
    c = {
        "car_first_registration_date": first,
        "car_fuel_type": fuel,
        "car_co2_emissions": 0 if fuel == "ELECTRIC" else r.choice(CO2),
        "car_engine_size": r.choice([999, 1549, 1550, 2400]),
        "car_list_price": r.choice([18000, 40000, 40001, 50000, 50001, 70000]),
    }
    x = r.random()
    if x < 0.2:
        c["car_has_no_emissions_certificate"] = True
        if r.random() < 0.5:
            del c["car_co2_emissions"]
    elif x < 0.4:
        c["car_is_motor_caravan"] = True
    elif x < 0.5:
        c["car_is_qualifying_taxi"] = True
        c["car_fuel_type"] = r.choice(["ELECTRIC", "ALTERNATIVE_FUEL"])
        c["car_co2_emissions"] = 0 if c["car_fuel_type"] == "ELECTRIC" else 30
    elif x < 0.55:
        c["car_is_ved_exempt"] = True
    return c


def adult(r, first):
    p = {
        "age": r.choice([26, 41, 58, 71]) if first else r.choice([20, 33, 68]),
        "employment_income": r.choice([0, 0, 7000, 18000, 34000, 70000]),
        "self_employment_income": r.choice([0, 0, -2500, 9000]),
    }
    if p["age"] > 66:
        p["state_pension_reported"] = r.choice([6000, 9500])
        p["private_pension_income"] = r.choice([0, 3000])
    return p


def homes():
    r = random.Random(27126)
    out = []
    for i in range(360):
        group = ["now", "carried", "packages", "awards"][i % 4]
        year = r.choice(YEARS[4:] if group in ("packages", "awards") else YEARS)
        nation = "NORTHERN_IRELAND" if group == "packages" and r.random() < 0.6 else r.choice(NATIONS)
        people, award = [], ""
        for j in range(r.choice([1, 2, 2, 3])):
            p = {k: {year: v} for k, v in adult(r, j == 0).items()}
            if j == 0 or r.random() < 0.5:
                c = car(r, year)
                if group == "carried":
                    back = r.choice([1, 1, 2, 3])
                    p |= {k: {year - back: v} for k, v in c.items()}
                    if r.random() < 0.4:
                        p["pip_m_category"] = {year - back: "STANDARD"}
                        p["car_ved_reduction"] = {year - back: r.choice(["YES", "NO"])}
                        if r.random() < 0.3:
                            p["car_ved_reduction"][year] = "YES"
                else:
                    p |= {k: {year: v} for k, v in c.items()}
                    if group == "now" and r.random() < 0.3:
                        p["pip_m_category"] = {year: "STANDARD"}
                        p["car_ved_reduction"] = {year: "YES"}
            if group == "packages" and j == 0:
                if nation == "NORTHERN_IRELAND":
                    p["pre_transfer_dla_weekly"] = {year - 1: 101.35}
                    p["pip_at_reassessment_weekly"] = {year - 1: 61.85}
                    p["ni_pip_supplementary_payment_weeks"] = {year - 1: 20, year: 40}
                if r.random() < 0.5:
                    p["pip_m_points"] = {year - 1: r.choice([8, 10, 12, 0])}
                    p["car_ved_reduction"] = {year - 1: "YES" if p["pip_m_points"][year - 1] in (8, 10) else "NO"}
            people.append(p)
        if group == "awards":
            d = people[0]
            award = r.choice(
                ["points now", "points before", "category now", "category before", "amount", "adp", "none", "enhanced"]
            )
            if award == "points now":
                d["pip_m_points"] = {year: r.choice([8, 11])}
            elif award == "points before":
                d["pip_m_points"] = {year - 2: r.choice([8, 11])}
            elif award == "category now":
                d["pip_m_category"] = {year: "STANDARD"}
            elif award == "category before":
                d["pip_m_category"] = {year - 2: "STANDARD"}
            elif award == "amount":
                d["pip_m"] = {year: 1500.0}
            elif award == "adp":
                d["adp_mobility_category"] = {year: "STANDARD"}
            elif award == "enhanced":
                d["pip_m_category"] = {year: "ENHANCED"}
                d["car_is_ved_exempt"] = {year: True}
            for q in people[1:]:
                k = r.choice(["", "pip now", "adp before", "pip dl"])
                if k == "pip now":
                    q["pip_m_category"] = {year: "ENHANCED"}
                elif k == "adp before":
                    q["adp_mobility_category"] = {year - 1: "ENHANCED"}
                elif k == "pip dl":
                    q["pip_dl_category"] = {year - 1: "STANDARD"}
        out.append(
            dict(
                group=group, year=year, nation=nation, people=people, award=award,
                child=r.random() < 0.35, couple=len(people) > 1 and r.random() < 0.7,
                rent=r.choice([0, 5200, 9000]),
            )
        )
    return out


def simulate(home):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    year = home["year"]
    names = [f"p{j}" for j in range(len(home["people"]))]
    people = {
        n: {k: v for k, v in p.items() if k in system.variables}
        for n, p in zip(names, home["people"])
    }
    first = names[:2] if home["couple"] else names[:1]
    units = {"one": list(first)} | {n: [n] for n in names if n not in first}
    if home["child"]:
        people["kid"] = {"age": {year: 7}}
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


TOTALS = ["vehicle_excise_duty", "household_tax", "gov_tax", "household_benefits"]
TOTALS += ["household_net_income", "income_tax", "universal_credit", "pension_credit"]
TOTALS += ["ni_pip_supplementary_payment"]


@pytest.mark.parametrize("part", range(4))
def test_homes(part):
    out = []
    for i, home in enumerate(homes()):
        if i % 4 != part:
            continue
        s, y = simulate(home), home["year"]
        duty = [round(float(x), 2) for x in s.calculate("car_vehicle_excise_duty", y)]
        out.append([i, duty, [round(float(s.calculate(n, y).sum()), 2) for n in TOTALS]])
    text = base64.b85encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    size = 350
    lines = [text[n : n + size] for n in range(0, len(text), size)]
    pytest.fail(
        "\n".join(f"@{part}:{n:03d}:{x}" for n, x in enumerate(lines)), pytrace=False
    )


def test_doc_claims():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    base = dict(
        age=44, car_first_registration_date="2022-05-01", car_fuel_type="PETROL",
        car_list_price=22000, car_engine_size=1550, car_has_no_emissions_certificate=True,
    )
    res = []

    def run(name, driver, partner, year=2026, nation="ENGLAND"):
        ps = {"d": {k: {2022: v} if k != "age" else {year: v} for k, v in base.items()} | driver, "q": {"age": {year: 42}} | partner}
        ps = {n: {k: v for k, v in p.items() if k in system.variables} for n, p in ps.items()}
        s = Simulation(situation={"people": ps, "benunits": {"b": {"members": ["d", "q"]}},
            "households": {"h": {"members": ["d", "q"], "country": {year: nation}}}})
        res.append(f"@@ {name}: {s.calculate('car_vehicle_excise_duty', year).tolist()} mcat {[str(x) for x in s.calculate('pip_m_category', year)]}")

    P = {"pip_m_points": {2023: 8}}
    E = "ENHANCED"
    run("points 2023, no category", P, {})
    run("points 2023, partner pip category same year 2023", P, {"pip_m_category": {2023: E}})
    run("points 2023, partner pip category 2022", P, {"pip_m_category": {2022: E}})
    run("points 2023, partner pip category 2024", P, {"pip_m_category": {2024: E}})
    run("points 2023, partner pip category 2025", P, {"pip_m_category": {2025: E}})
    run("points 2023, partner pip category 2026 (the charge year)", P, {"pip_m_category": {2026: E}})
    run("points 2023, partner pip category 2024 and 2026", P, {"pip_m_category": {2024: E, 2026: E}})
    run("points 2023, partner adp category 2024", P, {"adp_mobility_category": {2024: E}})
    run("points 2023, partner pip DAILY LIVING category 2024", P, {"pip_dl_category": {2024: E}})
    run("points 2026, partner pip category 2026", {"pip_m_points": {2026: 8}}, {"pip_m_category": {2026: E}})
    run("STANDARD 2023, partner category 2024", {"pip_m_category": {2023: "STANDARD"}}, {"pip_m_category": {2024: E}})
    run("STANDARD 2023 + YES, partner category 2024", {"pip_m_category": {2023: "STANDARD"}, "car_ved_reduction": {2023: "YES"}}, {"pip_m_category": {2024: E}})
    run("points 2023 + YES 2026, partner category 2024", P | {"car_ved_reduction": {2026: "YES"}}, {"pip_m_category": {2024: E}})
    run("272 days, 2025", {"pip_m_category": {2024: E}, "pip": {2025: 4006.17}}, {}, 2025)
    run("272 days split entered, 2025", {"pip_m_category": {2024: E}, "pip": {2025: 4006.17}, "pip_dl": {2025: 2871.54}}, {}, 2025)
    pytest.fail("\n".join(res), pytrace=False)


def test_dataset():
    """Forty made-up homes in a dataset: duty, export and reload."""
    from policyengine_uk import Microsimulation
    from policyengine_uk.data import UKSingleYearDataset
    from policyengine_uk.system import system
    from policyengine_uk.tests.test_state_pension_components import calculate, year_dataset

    r = random.Random(4)
    person = {"age": 40, "male": True, "months": 3, "weekly": 0}
    sim = Microsimulation(dataset=year_dataset([person] * 40, 2025))
    cars = [car(r, 2025) for _ in range(40)]
    default = {"car_first_registration_date": "1900-01-01", "car_fuel_type": "PETROL", "car_co2_emissions": 0,
        "car_engine_size": 0, "car_list_price": 0, "car_has_no_emissions_certificate": False,
        "car_is_motor_caravan": False, "car_is_qualifying_taxi": False, "car_is_ved_exempt": False}
    for name, d in default.items():
        if name in system.variables:
            values = [c.get(name, d) for c in cars]
            if name == "car_first_registration_date":
                values = np.array(values, dtype="datetime64[D]")
            sim.set_input(name, 2025, values)
    sim.set_input("pip_m_category", 2025, ["STANDARD" if n % 4 == 0 else "NONE" for n in range(40)])
    sim.set_input("adp_mobility_category", 2025, ["STANDARD" if n % 4 == 1 else "NONE" for n in range(40)])
    if "car_ved_reduction" in system.variables:
        sim.set_input("car_ved_reduction", 2025, ["YES" if n % 8 == 0 else "UNKNOWN" for n in range(40)])
    res = []
    for y in (2025, 2026, 2027):
        res.append(f"@d{y} " + ",".join(f"{x:g}" for x in calculate(sim, "car_vehicle_excise_duty", y)))
    # The next year's own categories, all NONE, leave last year's to be warned about.
    for name in ("pip_m_category", "adp_mobility_category"):
        sim.set_input(name, 2026, ["NONE"] * 40)
    for y in (2025, 2026):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            exported = UKSingleYearDataset.from_simulation(sim, y)
        res.append(f"@w{y} " + " | ".join(str(w.message)[:330] for w in caught if "InputLeftOut" in w.category.__name__))
        again = Microsimulation(dataset=exported)
        res.append(f"@e{y} " + ",".join(f"{x:g}" for x in calculate(again, "car_vehicle_excise_duty", y)))
        res.append(f"@s{y} " + ",".join(f"{x:g}" for x in calculate(sim, "car_vehicle_excise_duty", y)))
    pytest.fail("\n".join(res), pytrace=False)
