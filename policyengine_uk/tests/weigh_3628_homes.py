"""Made-up homes for one comparison. Not for merging."""

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

U = "gov.dwp.universal_credit."
S = U + "means_test.minimum_income_floor.suspended_months"
UPLIFT = U + "standard_allowance.temporary_increase.months"
RATE = U + "means_test.reduction_rate"
WA = U + "means_test.work_allowance."
LATER = {RATE: 0.55, WA + "with_housing": 335, WA + "without_housing": 557}
# Whole-year settings that stand for one month of 2021-22 each.
SETTINGS = {
    "pr": {},
    "main": {S: 0},
    "eased_uplift": {S: 12, UPLIFT: 12},
    "floor_uplift": {S: 0, UPLIFT: 12},
    "floor_63": {S: 0, UPLIFT: 0},
    "floor_55": {S: 0, UPLIFT: 0, **LATER},
}

AREAS = {
    "SCOTLAND": ["GLASGOW_CITY", "FIFE", "HIGHLAND"],
    "WALES": ["CARDIFF", "SWANSEA", "GWYNEDD"],
    "NORTHERN_IRELAND": ["BELFAST"],
    "NORTH_WEST": ["MANCHESTER"],
    "EAST_MIDLANDS": ["LEICESTER"],
    "LONDON": ["MERTON", "NEWHAM", "WESTMINSTER", "KINGSTON_UPON_THAMES"],
}


def draw(seed, n, regions, children="always", childcare=False):
    """Whole-pound amounts, each drawn evenly between two ends."""
    r = np.random.default_rng(seed)
    homes = []
    for _ in range(n):
        region = regions[r.integers(len(regions))]
        area = AREAS[region][r.integers(len(AREAS[region]))]
        people = [
            dict(
                age=int(r.integers(20, 61)),
                hours=int(r.integers(16, 46)) * 52,
                trade=int(r.integers(0, 25_001)),
                startup=bool(r.random() < 0.1),
            )
        ]
        couple = r.random() < 0.5
        if couple:
            kind = r.choice(["none", "pay", "trade"], p=[0.45, 0.35, 0.2])
            people.append(
                dict(
                    age=int(np.clip(people[0]["age"] + r.integers(-6, 7), 20, 62)),
                    hours=0 if kind == "none" else int(r.integers(8, 41)) * 52,
                    pay=int(r.integers(500, 25_001)) if kind == "pay" else 0,
                    trade=int(r.integers(0, 25_001)) if kind == "trade" else 0,
                    startup=False,
                )
            )
        few = 1 if children == "always" else 0
        for _ in range(int(r.integers(few, 4))):
            child = dict(age=int(r.integers(0, 16)), months=int(r.integers(0, 12)))
            if childcare and child["age"] < 12 and r.random() < 0.7:
                child["care"] = int(r.integers(500, 9_001))
            people.append(child)
        tenure = r.choice(
            ["RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"], p=[0.4, 0.3, 0.3]
        )
        homes.append(
            dict(
                region=region,
                area=area,
                people=people,
                couple=bool(couple),
                tenure=str(tenure),
                rent=0
                if tenure == "OWNED_OUTRIGHT"
                else int(r.integers(3_000, 12_001)),
                council_tax=int(r.integers(900, 2_401)),
                savings=int(
                    r.integers(6_000, 16_001)
                    if r.random() < 0.15
                    else r.integers(0, 6_000)
                ),
            )
        )
    return homes


def situation(homes, year):
    people, families, households = {}, {}, {}
    for i, h in enumerate(homes):
        names = []
        for j, p in enumerate(h["people"]):
            name = f"p{i}_{j}"
            names.append(name)
            people[name] = {
                "age": {year: p["age"]},
                "months_since_last_birthday": {year: p.get("months", 6)},
                "hours_worked": {year: p.get("hours", 0)},
                "self_employment_income": {year: p.get("trade", 0)},
                "employment_income": {year: p.get("pay", 0)},
                "uc_is_in_startup_period": {year: p.get("startup", False)},
                "would_claim_scp": {year: True},
                "childcare_expenses": {year: p.get("care", 0)},
            }
        families[f"f{i}"] = {
            "members": names,
            "would_claim_uc": {year: True},
            "would_claim_council_tax_reduction": {year: True},
        }
        households[f"h{i}"] = {
            "members": names,
            "region": {year: h["region"]},
            "local_authority": {year: h["area"]},
            "tenure_type": {year: h["tenure"]},
            "rent": {year: h["rent"]},
            "council_tax": {year: h["council_tax"]},
            "savings": {year: h["savings"]},
        }
    return {"people": people, "benunits": families, "households": households}


def run(homes, year, setting):
    reform = SETTINGS[setting] if isinstance(setting, str) else setting
    if not reform:
        return Simulation(situation=situation(homes, year))
    sim = Simulation(
        situation=situation(homes, year),
        scenario=Scenario(parameter_changes=dict(reform)),
    )
    for path, value in reform.items():
        node = sim.tax_benefit_system.parameters(year)
        for part in path.split("."):
            node = getattr(node, part)
        assert abs(float(node) - value) < 1e-9, (path, float(node), value)
    return sim


def by_home(sim, name, year):
    return np.asarray(
        sim.calculate(name, year, map_to="household"), dtype=np.float64
    )
