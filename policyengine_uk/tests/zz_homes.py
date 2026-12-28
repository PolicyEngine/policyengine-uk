"""Made-up homes: PIP activity descriptors. law() uses nothing of the model."""
import json
import random
import sys
from multiprocessing import Pool

YEARS = [2019, 2022, 2023, 2024, 2025, 2026]
# Weekly rates: daily living standard, enhanced; mobility standard, enhanced.
RATES = {2019: (58.70, 87.65, 23.20, 61.20), 2022: (61.85, 92.40, 24.45, 64.50), 2023: (68.10, 101.75, 26.90, 71.00), 2024: (72.65, 108.55, 28.70, 75.75), 2025: (73.90, 110.40, 29.20, 77.05), 2026: (76.70, 114.60, 30.30, 80.00)}
# SI 2013/377 Schedule 1, Parts 2 and 3, read on legislation.gov.uk.
SCHEDULE = {
    "pip_dl_preparing_food": "0 2 2 2 4 8", "pip_dl_taking_nutrition": "0 2 2 4 6 10",
    "pip_dl_managing_therapy": "0 1 2 4 6 8", "pip_dl_washing_and_bathing": "0 2 2 2 3 4 8",
    "pip_dl_managing_toilet_needs": "0 2 2 4 6 8", "pip_dl_dressing_and_undressing": "0 2 2 2 4 8",
    "pip_dl_communicating_verbally": "0 2 4 8 12", "pip_dl_reading_and_understanding": "0 2 2 4 8",
    "pip_dl_engaging_with_people": "0 2 4 8", "pip_dl_making_budgeting_decisions": "0 2 4 6",
    "pip_m_planning_and_following_journeys": "0 4 8 10 10 12", "pip_m_moving_around": "0 4 8 10 12 12",
}
SCHEDULE = {k: [int(x) for x in v.split()] for k, v in SCHEDULE.items()}
NEW = set(SCHEDULE) | {"pip_dl_activity_points", "pip_m_activity_points"}
CARS = {
    "no certificate": dict(car_engine_size=1550, car_fuel_type="PETROL", car_list_price=22000, car_has_no_emissions_certificate=True, car_first_registration_date="2018-05-01"),
    "certified": dict(car_engine_size=1550, car_fuel_type="PETROL", car_list_price=22000, car_co2_emissions=140, car_first_registration_date="2018-05-01"),
    "historic": dict(car_engine_size=1550, car_fuel_type="PETROL", car_list_price=2000, car_co2_emissions=0, car_has_no_emissions_certificate=True, car_first_registration_date="1960-05-01"),
}
OUT = "pip adult_disability_payment pip_dl pip_m adp_daily_living adp_mobility car_vehicle_excise_duty universal_credit housing_benefit pension_credit council_tax_reduction carers_allowance working_tax_credit child_tax_credit child_benefit income_tax household_benefits household_tax household_net_income hbai_household_net_income".split()


def band(points):
    return "ENHANCED" if points >= 12 else "STANDARD" if points >= 8 else "NONE"


def homes():
    r = random.Random(35620)
    hs = []
    for n in range(300):
        year = YEARS[n % 6]
        h = dict(n=n, year=year, new=n % 12 < 6, region=r.choice(["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "SCOTLAND", "NORTHERN_IRELAND"]))
        h["rent"] = r.choice([0, 5200, 7800])
        h["uc"] = r.random() < 0.7 and year > 2019
        h["pair"] = r.random() < 0.5
        h["lodger"] = r.random() < 0.2  # another adult, in a benefit unit of their own
        h["kids"] = [r.randint(1, 15) for _ in range(r.choice([0, 0, 1, 2]))]
        h["car"] = r.choice([None, None, *CARS])
        h["people"] = []
        for i in range(1 + h["pair"] + h["lodger"]):
            old = r.random() < 0.15
            p = {"age": {year: r.randint(68, 80) if old else r.randint(20, 62)}, "employment_income": {year: 0 if old or r.random() < 0.5 else r.choice([6000, 14000, 24000, 45000])}, "state_pension_reported": {year: 9000 if old else 0}}
            if h["region"] == "SCOTLAND" and year in (2022, 2023, 2024, 2025) and r.random() < 0.5:
                p["has_transferred_to_adp"] = {year: True}
            for c in ("dl", "m"):
                early = r.choice([None, None, "category", "points"])
                if early:
                    v = r.choice(["STANDARD", "ENHANCED"]) if early == "category" else r.choice([0, 4, 7, 8, 9, 11, 12, 15])
                    p[f"pip_{c}_{early}"] = {year - 2 if year > 2020 else year - 1: v}
                if i and r.random() < 0.35 or (not h["new"] and r.random() < 0.3):
                    kind = r.choice(["category", "points"])
                    v = r.choice(["STANDARD", "ENHANCED"]) if kind == "category" else r.choice([0, 7, 8, 11, 12])
                    p.setdefault(f"pip_{c}_{kind}", {})[year] = v
                elif h["new"] and (i == 0 or r.random() < 0.3):
                    when = year if r.random() < 0.75 or year == 2019 else year - 1
                    if r.random() < 0.15:
                        p[f"pip_{c}_activity_points"] = {when: r.choice([0, 4, 7, 8, 11, 12, 20])}
                    else:
                        names = [k for k in SCHEDULE if k.startswith(f"pip_{c}_")]
                        for k in r.sample(names, r.randint(1, 5 if c == "dl" else 2)):
                            p[k] = {when: "ABCDEFG"[r.randrange(len(SCHEDULE[k]))]}
            h["people"].append(p)
        hs.append(h)
    return hs


def law(p, c, year):
    """The band of the latest assessment up to the year, and None if none."""
    years = {}
    for k, given in p.items():
        if not k.startswith(f"pip_{c}_"):
            continue
        for y, v in given.items():
            if y > year:
                continue
            if k.endswith("_category"):
                years.setdefault(y, {})["award"] = v
            elif k in SCHEDULE:
                e = years.setdefault(y, {})
                e["sum"] = e.get("sum", 0) + SCHEDULE[k]["ABCDEFG".index(v)]
            else:
                years.setdefault(y, {})["sum"] = v
    if not years:
        return "NONE"
    last = years[max(years)]
    return last.get("award") or band(last["sum"])


def by_hand(h):
    total = 0
    for p in h["people"]:
        ds, de, ms, me = RATES[h["year"]]
        total += 52 * {"NONE": 0, "STANDARD": ds, "ENHANCED": de}[law(p, "dl", h["year"])]
        total += 52 * {"NONE": 0, "STANDARD": ms, "ENHANCED": me}[law(p, "m", h["year"])]
    return total


def one(job):
    h, mode = job
    from policyengine_uk import Simulation

    y = h["year"]
    people = {}
    for i, p in enumerate(h["people"]):
        p = dict(p)
        if mode in ("base", "off"):
            p = {k: v for k, v in p.items() if k not in NEW}
        if mode == "own":
            bands = {f"pip_{c}_category": {y: law(p, c, y)} for c in ("dl", "m")}
            p = {k: v for k, v in p.items() if not k.startswith("pip_")} | bands
        if i == 0 and h["car"]:
            p.update({k: {y: v} for k, v in CARS[h["car"]].items()})
            if mode in ("own", "answered"):
                p["car_ved_reduction"] = {y: "YES" if any(law(q, "m", y) == "STANDARD" for q in h["people"][:1]) else "NO"}
        people[f"a{i}"] = p
    for i, age in enumerate(h["kids"]):
        people[f"k{i}"] = {"age": {y: age}}
    family = [n for n in people if n != ("a2" if h["pair"] else "a1") or not h["lodger"]]
    units = {"one": {"members": family, "would_claim_uc": {y: h["uc"]}}}
    if h["lodger"]:
        units["two"] = {"members": [n for n in people if n not in family], "would_claim_uc": {y: h["uc"]}}
    home = {"members": list(people), "region": {y: h["region"]}, "rent": {y: h["rent"]}, "council_tax": {y: 1500}, "tenure_type": {y: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {y: 0}}
    sim = Simulation(situation={"people": people, "benunits": units, "households": {"home": home}})
    return str(h["n"]), {v: float(sim.calculate(v, y, map_to="household")[0]) for v in OUT}


def main(mode, out):
    import policyengine_uk

    jobs = [(h, mode) for h in homes() if mode in ("base", "off") or h["new"]]
    with Pool(4) as pool:
        res = dict(pool.map(one, jobs, chunksize=4))
    json.dump({"_file": policyengine_uk.__file__, **res}, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
