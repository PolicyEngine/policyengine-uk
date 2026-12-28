"""Made-up homes for reading a join. law() uses nothing of the model."""
import json
import random
import sys
from multiprocessing import Pool

# Published weekly rates: daily living standard, enhanced; mobility standard, enhanced.
RATES = {2015: (55.10, 82.30, 21.80, 57.45), 2016: (55.10, 82.30, 21.80, 57.45), 2017: (55.65, 83.10, 22.00, 58.00), 2018: (57.30, 85.60, 22.65, 59.75), 2019: (58.70, 87.65, 23.20, 61.20), 2020: (59.70, 89.15, 23.60, 62.25), 2021: (60.00, 89.60, 23.70, 62.55), 2022: (61.85, 92.40, 24.45, 64.50), 2023: (68.10, 101.75, 26.90, 71.00), 2024: (72.65, 108.55, 28.70, 75.75), 2025: (73.90, 110.40, 29.20, 77.05), 2026: (76.70, 114.60, 30.30, 80.00)}
# Yearly duty on a 1,600 cc car of 1999.
DUTY = {2015: 230, 2016: 235, 2017: 240, 2018: 250, 2019: 265, 2020: 270, 2021: 280, 2022: 295, 2023: 325, 2024: 345, 2025: 360, 2026: 375}
P = {
    "pip_dl_preparing_food": (0, 2, 2, 2, 4, 8), "pip_dl_taking_nutrition": (0, 2, 2, 4, 6, 10),
    "pip_dl_managing_therapy": (0, 1, 2, 4, 6, 8), "pip_dl_washing_and_bathing": (0, 2, 2, 2, 3, 4, 8),
    "pip_dl_managing_toilet_needs": (0, 2, 2, 4, 6, 8), "pip_dl_dressing_and_undressing": (0, 2, 2, 2, 4, 8),
    "pip_dl_communicating_verbally": (0, 2, 4, 8, 12), "pip_dl_reading_and_understanding": (0, 2, 2, 4, 8),
    "pip_dl_engaging_with_people": (0, 2, 4, 8), "pip_dl_making_budgeting_decisions": (0, 2, 4, 6),
    "pip_m_planning_and_following_journeys": (0, 4, 8, 10, 10, 12), "pip_m_moving_around": (0, 4, 8, 10, 12, 12),
}
NEW = set(P) | {"pip_dl_activity_points", "pip_m_activity_points"}
CARS = {
    "old": dict(car_engine_size=1600, car_fuel_type="PETROL", car_list_price=9000, car_has_no_emissions_certificate=True, car_first_registration_date="1999-05-01"),
    "nocert": dict(car_engine_size=1600, car_fuel_type="PETROL", car_list_price=22000, car_has_no_emissions_certificate=True, car_first_registration_date="2017-06-01"),
    "historic": dict(car_engine_size=1600, car_fuel_type="PETROL", car_list_price=2000, car_has_no_emissions_certificate=True, car_first_registration_date="1960-05-01"),
}
OUT = "pip adult_disability_payment pip_dl pip_m adp_daily_living adp_mobility car_vehicle_excise_duty universal_credit housing_benefit pension_credit council_tax_reduction esa_income income_support carers_allowance carer_support_payment working_tax_credit child_tax_credit child_benefit severe_disability_premium enhanced_disability_premium ni_pip_supplementary_payment cost_of_living_support_payment scottish_child_payment winter_fuel_allowance benefit_cap_reduction income_tax household_benefits household_tax household_net_income hbai_household_net_income".split()


def letters(r, c, want=None, most=5):
    names = [k for k in P if k.startswith(f"pip_{c}_")]
    while True:
        d = {k: r.randrange(len(P[k])) for k in r.sample(names, r.randint(1, most if c == "dl" else 2))}
        if want is None or sum(P[k][i] for k, i in d.items()) == want:
            return {k: "ABCDEFG"[i] for k, i in d.items()}


def homes(part):
    r = random.Random(77123)
    hs = []
    for n in range(336):
        g = "ordinary" if n < 112 else "limits" if n < 200 else "two families" if n < 280 else "over years"
        y = 2015 + n % 16
        if g == "over years" and y < 2018:
            y += 3
        nation = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][(n // 16 + n) % 4]
        region = r.choice(["LONDON", "NORTH_EAST", "SOUTH_WEST"]) if nation == "ENGLAND" else nation
        h = dict(n=n, g=g, year=y, region=region, rent=r.choice([0, 5200, 7800]), uc=y > 2017 and r.random() < 0.7, car=r.choice([None, "old", "nocert", "historic"]), answered=r.random() < 0.5)
        h["kids"] = [r.randint(1, 15) for _ in range(r.choice([0, 0, 1, 2]))]
        shape = r.choice(["single", "single", "pair", "teen"])
        ages = [("one", r.choice([r.randint(20, 62)] * 5 + [r.randint(69, 82)]))]
        if shape == "pair":
            ages.append(("one", r.randint(20, 62)))
        if shape == "teen":
            ages.append(("one", 17))
        if g == "two families" or (g == "limits" and r.random() < 0.3):
            ages += [("two", r.randint(20, 62))] * r.choice([1, 1, 2])
        h["people"] = []
        for i, (unit, age) in enumerate(ages):
            old = age > 65
            p = {"age": {y: age}, "employment_income": {y: 0 if old or age < 18 or r.random() < 0.5 else r.choice([6000, 14000, 24000, 45000])}, "state_pension_reported": {y: 8500 if old else 0}}
            if nation == "SCOTLAND" and y in (2022, 2023, 2024, 2025) and r.random() < 0.6:
                p["has_transferred_to_adp"] = {y: True}
            if g == "ordinary" and (i == 0 or r.random() < 0.5):
                p |= {k: {y: v} for k, v in letters(r, "dl").items()}
                if r.random() < 0.7:
                    p |= {k: {y: v} for k, v in letters(r, "m").items()}
            if g == "limits":
                p |= {k: {y: v} for k, v in letters(r, "dl", [7, 8, 11, 12][(n + i) % 4]).items()}
                p |= {k: {y: v} for k, v in letters(r, "m", [4, 8, 10, 12][(n // 4 + i) % 4]).items()}
            if g == "two families":
                for c in ("dl", "m"):
                    when = y - 1 if y > 2015 and r.random() < 0.25 else y
                    kind = "letters" if i == 0 else r.choice(["letters"] * 4 + ["activity_points", "points", "category", None])
                    if kind == "letters":
                        p |= {k: {when: v} for k, v in letters(r, c).items()}
                    elif kind == "category":
                        p[f"pip_{c}_category"] = {when: r.choice(["STANDARD", "ENHANCED"])}
                    elif kind:
                        p[f"pip_{c}_{kind}"] = {when: r.choice([0, 7, 8, 11, 12, 20])}
            if g == "over years":
                for c in ("dl", "m"):
                    first = letters(r, c)
                    p |= {k: {y - 2: v} for k, v in first.items()}
                    then = r.choice(["same", "new letter", "zero", "points", "category", "activity_points"])
                    if then == "new letter":
                        k = r.choice(list(first))
                        p[k] = p[k] | {y - 1: "ABCD"[r.randrange(4)]}
                    elif then in ("zero", "points"):
                        p[f"pip_{c}_points"] = {y - r.choice([0, 1]): 0 if then == "zero" else r.choice([7, 8, 12])}
                    elif then == "category":
                        p[f"pip_{c}_category"] = {y - r.choice([0, 1]): r.choice(["STANDARD", "ENHANCED"])}
                    elif then == "activity_points":
                        p["pip_%s_activity_points" % c] = {y - 1: r.choice([0, 7, 8, 12])}
            h["people"].append((unit, p))
        hs.append(h)
    return [h for h in hs if h["n"] % 2 == part]


def law(p, c, year):
    """The rate of the latest assessment up to the year."""
    band = lambda s: "ENHANCED" if s >= 12 else "STANDARD" if s >= 8 else "NONE"
    def last(k):
        return max((y for y in p.get(k, {}) if y <= year), default=0)
    given = {k: last(k) for k in P if k.startswith(f"pip_{c}_") and last(k)}
    best = max([(last(f"pip_{c}_category"), 4), (last(f"pip_{c}_points"), 3), (last(f"pip_{c}_activity_points"), 2), (max(given.values(), default=0), 1)])
    y, kind = best
    if not y:
        return "NONE"
    if kind == 4:
        return p[f"pip_{c}_category"][y]
    if kind == 3:
        return band(p[f"pip_{c}_points"][y])
    if kind == 2:
        return band(p[f"pip_{c}_activity_points"][y])
    return band(sum(P[k]["ABCDEFG".index(p[k][z])] for k, z in given.items()))


def one(job):
    h, mode = job
    from policyengine_uk import Simulation

    y = h["year"]
    people, units = {}, {}
    for i, (unit, p) in enumerate(h["people"]):
        p = dict(p)
        if mode in ("base", "off"):
            p = {k: v for k, v in p.items() if k not in NEW}
        if mode == "own":
            bands = {f"pip_{c}_category": {y: law(p, c, y)} for c in ("dl", "m")}
            p = {k: v for k, v in p.items() if not k.startswith("pip_")} | bands
        if i == 0 and h["car"]:
            p |= {k: {y: v} for k, v in CARS[h["car"]].items()}
            if h["answered"]:
                p["car_ved_reduction"] = {y: "YES" if law(h["people"][0][1], "m", y) == "STANDARD" else "NO"}
        people[f"a{i}"] = p
        units.setdefault(unit, []).append(f"a{i}")
    for i, age in enumerate(h["kids"]):
        people[f"k{i}"] = {"age": {y: age}}
        units["one"].append(f"k{i}")
    situation = {
        "people": people,
        "benunits": {u: {"members": m, "would_claim_uc": {y: h["uc"]}} for u, m in units.items()},
        "households": {"home": {"members": list(people), "region": {y: h["region"]}, "rent": {y: h["rent"]}, "council_tax": {y: 1500}, "tenure_type": {y: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}, "savings": {y: 0}}},
    }
    sim = Simulation(situation=situation)
    out = {v: float(sim.calculate(v, y, map_to="household")[0]) for v in OUT}
    pip = sim.tax_benefit_system.parameters(y).gov.dwp.pip
    out["_rates"] = [float(pip.daily_living.standard), float(pip.daily_living.enhanced), float(pip.mobility.standard), float(pip.mobility.enhanced)]
    return str(h["n"]), out


def main(mode, part, out):
    import policyengine_uk

    with Pool(4) as pool:
        res = dict(pool.map(one, [(h, mode) for h in homes(int(part))], chunksize=4))
    json.dump({"_file": policyengine_uk.__file__, **res}, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
