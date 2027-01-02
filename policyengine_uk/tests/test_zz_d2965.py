"""Drawn homes: owners against the same homes as tenants, and homes without the inputs."""

import hashlib
import random

import numpy as np

from policyengine_uk import CountryTaxBenefitSystem, Simulation

Q = "has_qualifying_site_or_mooring_liability"
S = "qualifying_site_or_mooring_provider_is_social"
KNOWN = set(CountryTaxBenefitSystem().variables)
AREAS = [
    ("ENGLAND", "LONDON", "INNER_SOUTH_EAST_LONDON"),
    ("WALES", "WALES", "CARDIFF"),
    ("SCOTLAND", "SCOTLAND", "GREATER_GLASGOW"),
    ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
]
OUT = ["uc_housing_costs_element", "universal_credit", "housing_benefit", "pension_credit", "council_tax_benefit"]


def draw(rng, i, owners):
    area = AREAS[i % 4]
    home = {
        "country": area[0], "region": area[1], "brma": area[2],
        "accommodation_type": "MOBILE" if owners else rng.choice(["MOBILE", "FLAT", "HOUSE_DETACHED"]),
        "rent": round(rng.uniform(300, 14000), 2),
        "council_tax": round(rng.uniform(600, 2500), 2),
        "num_bedrooms": rng.choice([0, 1, 2, 3, 4]),
        "tenure_type": rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE"]) if owners
        else rng.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL", "RENT_FROM_HA"]),
    }
    social = rng.random() < 0.5
    if area[0] == "NORTHERN_IRELAND" and social and owners:
        home["num_bedrooms"] = 0
    families = []
    for f in range(rng.choice([1, 1, 2, 2, 3])):
        owes = f == 0 or rng.random() < 0.5
        age = rng.choice([19, 24, 35, 50, 60, 70, 80])
        people = [(age, rng.choice([0, 0, rng.randrange(0, 30000)]))]
        pair = rng.random() < 0.4
        if pair:
            people.append((min(95, age + rng.choice([-1, 0, 3, 8])), rng.choice([0, rng.randrange(0, 20000)])))
        for _ in range(rng.choice([1, 2, 3]) if i % 3 == 0 and f == 0 else 0):
            people.append((rng.randrange(0, 16), 0))
        facts = {"is_married": pair}
        if rng.random() < 0.2:
            facts["housing_benefit_assessable_capital"] = rng.choice([6000, 12000, 16000, 16001])
        if rng.random() < 0.2:
            facts["would_claim_uc"] = False
        if rng.random() < 0.2:
            facts["housing_benefit_reported"] = 500
        families.append((people, facts, owes))
    return home, families, social


def simulate(homes, year, kind):
    z = {"people": {}, "benunits": {}, "households": {}}
    for h, (home, families, social) in enumerate(homes):
        home = dict(home)
        names = []
        if kind == "tenant":
            home["tenure_type"] = "RENT_FROM_HA" if social else "RENT_PRIVATELY"
        for f, (people, facts, owes) in enumerate(families):
            facts = dict(facts)
            mine = []
            for k, (age, pay) in enumerate(people):
                n = f"p{h}_{f}_{k}"
                mine.append(n)
                z["people"][n] = {
                    "age": {year: age},
                    "employment_income": {year: pay},
                    "state_pension": {year: 0 if age < 67 else 6000},
                    "is_household_head": {year: f == 0 and k == 0},
                }
            if kind == "owner":
                facts[Q] = owes
                facts[S] = social
            if kind == "tenant":
                facts["liable_for_share_of_household_rent"] = owes and f > 0
            names += mine
            z["benunits"][f"b{h}_{f}"] = {"members": mine, **{k: {year: v} for k, v in facts.items()}}
        z["households"][f"h{h}"] = {"members": names, **{k: {year: v} for k, v in home.items()}}
    return Simulation(situation=z)


def results(sim, year):
    out = {n: np.asarray(sim.calculate(n, year)) for n in OUT}
    out["net"] = np.asarray(sim.calculate("household_net_income", year))
    return out


def test_without_the_inputs():
    rng = random.Random(2965)
    lines = []
    for year in range(2015, 2028):
        homes = [draw(rng, i, False) for i in range(28)]
        got = results(simulate(homes, year, "plain"), year)
        raw = b"".join(got[n].tobytes() for n in got)
        lines.append(f"DIAG plain {year} {hashlib.sha256(raw).hexdigest()[:20]} net {got['net'].sum():.2f} uc {got['universal_credit'].sum():.2f} hb {got['housing_benefit'].sum():.2f}")
    raise AssertionError("\n".join(lines))


def test_owner_is_paid_as_a_tenant():
    if Q not in KNOWN:
        return
    rng = random.Random(29650)
    lines, count, off, paid = [], 0, 0, 0
    for year in range(2015, 2028):
        homes = [draw(rng, i, True) for i in range(28)]
        owner = results(simulate(homes, year, "owner"), year)
        tenant = results(simulate(homes, year, "tenant"), year)
        which = [h for h, (_, fs, _) in enumerate(homes) for _ in fs]
        for n in OUT:
            for j, h in enumerate(which):
                if homes[h][0]["country"] == "NORTHERN_IRELAND" and year < 2018:
                    continue
                count += 1
                paid += owner[n][j] > 0 and n in ("housing_benefit", "uc_housing_costs_element")
                if abs(owner[n][j] - tenant[n][j]) > 0.001:
                    off += 1
                    if len(lines) < 40:
                        lines.append(f"DIAG off {year} {n} owner {owner[n][j]:.2f} tenant {tenant[n][j]:.2f} family {j - which.index(h)} {homes[h]}")
    lines.insert(0, f"DIAG compared {count} off {off} housing paid {paid}")
    raise AssertionError("\n".join(lines))
