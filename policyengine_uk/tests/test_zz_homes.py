import random

AWARDS = [
    {"pip_dl_category": "STANDARD"}, {"pip_dl_category": "ENHANCED"},
    {"pip_m_category": "STANDARD"}, {"pip_m_category": "ENHANCED"},
    {"dla_sc_category": "LOWER"}, {"dla_sc_category": "HIGHER"},
    {"dla_m_category": "LOWER"}, {"armed_forces_independence_payment": 7000},
]
COUNTS = {2015: 46, 2017: 46, 2020: 46, 2022: 46, 2023: 46, 2024: 46, 2025: 24}


def homes(year):
    r = random.Random(3626 * year)
    out = []
    for i in range(COUNTS[year]):
        kind = i % 2 == 0  # the kind the change is for: a worker with an award
        couple = r.random() < 0.45
        kids = r.choice([0, 0, 0, 1, 2])
        adults = []
        for j in range(1 + couple):
            works = j == 0 or r.random() < 0.5
            hours = r.choice([15, 16, 16, 20, 24, 29, 30, 37]) if works else 0
            age = r.choice([17, 19, 22, 24, 25, 30, 41, 52, 59, 60]) if not (couple or kids) else r.choice([20, 22, 24, 25, 33, 47, 58, 60])
            a = {"age": age, "gender": "MALE", "hours_worked": hours * 52,
                 "employment_income": round(hours * 52 * r.choice([4, 7.5, 9, 12, 20]) + r.randrange(100) / 100, 2) if hours else 0}
            adults.append(a)
        if kind:
            adults[0].update(r.choice(AWARDS))
            if year >= 2022 and r.random() < 0.15:
                for k in ("pip_dl_category", "pip_m_category", "dla_sc_category", "dla_m_category", "armed_forces_independence_payment"):
                    adults[0].pop(k, None)
                adults[0]["adult_disability_payment"] = 3000
            x = r.random()
            if x < 0.1:
                adults[0]["meets_wtc_schedule_1"] = False
            elif x < 0.25:
                adults[0]["is_disabled_for_benefits"] = True
            if couple and r.random() < 0.4:
                adults[1].update(r.choice(AWARDS))
        else:
            x = r.random()
            if x < 0.25:
                adults[0]["is_disabled_for_benefits"] = True
            elif x < 0.5 and couple:
                adults[1].update(r.choice(AWARDS))
        claims = r.random() < 0.9
        adults[0]["working_tax_credit_reported"] = 1 if claims else 0
        adults[0]["child_tax_credit_reported"] = 1 if claims and kids else 0
        children = [{"age": r.randrange(max(3, year - 2015), 15)} for _ in range(kids)]
        rent = r.choice([0, 0, 3000, 5200, 7800]) if min(a["age"] for a in adults) >= 18 else 0
        if rent:
            adults[0]["housing_benefit_reported"] = 1
        out.append({"adults": adults, "children": children, "rent": rent,
                    "uc": year >= 2022 and r.random() < 0.08})
    if year == 2024:
        w = {"age": 40, "gender": "MALE", "hours_worked": 832, "employment_income": 7000, "working_tax_credit_reported": 1}
        s, e = {"pip_dl_category": "STANDARD"}, {"pip_dl_category": "ENHANCED"}
        def home(*adults, rent=0):
            return {"adults": list(adults), "children": [], "rent": rent, "uc": False}
        out += [home({**w, **s}),
                home({**w, **e, "employment_income": 3500}, {**w, **e, "employment_income": 3500, "working_tax_credit_reported": 0}),
                home({**w, **s, "age": 22, "hours_worked": 1560}),
                home({**w, **e, "age": 22, "hours_worked": 1560, "employment_income": 3500}, {**w, **e, "age": 22, "hours_worked": 1560, "employment_income": 3500, "working_tax_credit_reported": 0})]
        out += [home({**w, **s, "housing_benefit_reported": 1}, rent=x) for x in (3000, 3016, 3523, 4000, 4160, 5200, 6000)]
        out += [home({**w, **s, "is_disabled_for_benefits": False, "employment_income": x, "housing_benefit_reported": 1}, rent=y) for x in (5000, 6000, 7000, 8000) for y in (5200, 6240)]
    return out


import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system


@pytest.mark.parametrize("year", list(COUNTS))
def test_homes(year):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(homes(year)):
        names = []
        for j, p in enumerate(h["adults"] + h["children"]):
            n = f"p{i}_{j}"
            people[n] = {k: {year: v} for k, v in p.items() if k in system.variables}
            people[n]["is_claimant_or_partner"] = {year: j < len(h["adults"])}
            names.append(n)
        benunits[f"b{i}"] = {"members": names, "would_claim_uc": {year: h["uc"]},
                             "would_claim_uc_at_legacy_closure": {year: False}}
        households[f"h{i}"] = {"members": names, "region": {year: "LONDON"}, "rent": {year: h["rent"]},
                               "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}}
    s = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    v = [s.calculate(x, year) for x in ("working_tax_credit", "child_tax_credit", "housing_benefit", "household_net_income")]
    rows = [f"{i} " + " ".join(f"{float(x[i]):.2f}" for x in v) for i in range(len(households))]
    pytest.fail("\n".join(f"@{year}@ " + "|".join(rows[k:k + 8]) for k in range(0, len(rows), 8)), pytrace=False)
