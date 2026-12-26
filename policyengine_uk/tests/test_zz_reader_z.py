import base64, random, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation

NATIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
FOSTER = "is_looked_after_by_local_authority"
FACT = "is_before_first_september_following_16th_birthday"
VARS = ["uc_childcare_element", "universal_credit",
        "council_tax_reduction_working_age_childcare_deduction",
        "council_tax_reduction", "household_net_income"]


def first_monday(year):
    import datetime
    d = datetime.date(year, 9, 1)
    while d.weekday():
        d += datetime.timedelta(1)
    return d.year * 10000 + d.month * 100 + d.day


def draw(rng, year):
    region = rng.choice(NATIONS)
    couple = rng.random() < 0.4
    pay = rng.choice([0, 8000, 12000, 20000, 28000, 31000, 34000, 41500, 43000, 60000])
    adults = [{"age": 40, "employment_income": pay, "weekly_hours": rng.choice([35, 35, 35, 10])}]
    if couple:
        adults.append({"age": 38, "employment_income": rng.choice([0, 9000, 15000]), "weekly_hours": rng.choice([20, 35])})
    if rng.random() < 0.15:
        adults[0]["childcare_expenses"] = rng.choice([1000, 5000])
    kids = []
    for _ in range(rng.choice([0, 1, 2, 2, 3])):
        age = rng.choice([0, 3, 8, 14, 15, 16, 17, 18])
        month_day = rng.choice([101, 407, 831, 901, 902, 905, 908, 1201])
        # Age on the model's day is given with a birthday that agrees with it.
        born = (year - age - (1 if month_day > 1006 else 0)) * 10000 + month_day
        k = {"age": age, "date_of_birth": born,
             "childcare_expenses": rng.choice([0, 0, 900, 2000, 6000, 15000, -300])}
        if rng.random() < 0.25 and age < 18:
            k[FOSTER] = True
        if rng.random() < 0.25:
            k["is_disabled_for_benefits"] = True
        if age >= 16:
            k["in_FE"] = True
        kids.append(k)
    return region, adults, kids, rng.random() < 0.5


def build(homes, year, reform=None):
    P, B, H = {}, {}, {}
    for i, (region, adults, kids, uc) in enumerate(homes):
        m = []
        for j, a in enumerate(adults + kids):
            n = f"p{i}_{j}"
            m.append(n)
            P[n] = {k: {year: v} for k, v in a.items()}
        P[f"o{i}"] = {"age": {year: 30}, "employment_income": {year: 9000}}
        P[f"c{i}"] = {"age": {year: 2}, "childcare_expenses": {year: 700}}
        B[f"b{i}"] = {"members": m, "would_claim_uc": {year: uc}}
        B[f"z{i}"] = {"members": [f"o{i}", f"c{i}"], "would_claim_uc": {year: True}}
        H[f"h{i}"] = {"members": m + [f"o{i}", f"c{i}"], "region": {year: region}, "council_tax": {year: 2000}}
    return Simulation(situation={"people": P, "benunits": B, "households": H}, **({"reform": reform} if reform else {}))


def oracle_deduction(home, year):
    region, adults, kids, uc = home
    if region not in ("WALES", "SCOTLAND"):
        return 0
    if any(a["weekly_hours"] < 16 for a in adults):
        return 0
    ok = []
    for k in kids:
        if k.get(FOSTER):
            continue
        b, md = divmod(k["date_of_birth"], 10000)
        attain = b + (16 if k.get("is_disabled_for_benefits") else 15)
        end = first_monday(attain)
        if md >= end % 10000:
            end = first_monday(attain + 1)
        if end > year * 10000 + 406:  # some of the year is before the cut-off
            ok.append(max(k["childcare_expenses"], 0))
    if not ok:
        return 0
    cost = sum(ok) + sum(max(a.get("childcare_expenses", 0), 0) for a in adults)
    return min(cost, 52 * (300 if sum(c > 0 for c in ok) >= 2 else 175))


def oracle_costs(home, year):
    region, adults, kids, uc = home
    ok = []
    for k in kids:
        if k.get(FOSTER):
            continue
        b, md = divmod(k["date_of_birth"], 10000)
        sept = b + 16 + (md >= 901)
        if k["age"] < 16 or sept >= year:
            ok.append(max(k["childcare_expenses"], 0))
    if not ok:
        return 0
    return sum(ok) + sum(max(a.get("childcare_expenses", 0), 0) for a in adults)



def test_element_rule():
    rng = random.Random(4417)
    n = wrong = 0
    bad = []
    for year in [y for y in range(2015, 2031) if y != 2023]:
        homes = []
        while len(homes) < 80:
            h = draw(rng, year)
            if h[2]:
                for a in h[1]:
                    a["employment_income"] = max(a["employment_income"], 6000)
                homes.append((h[0], h[1], h[2], True))
        sim = build(homes, year)
        el = sim.calculate("uc_childcare_element", year)[::2]
        cap = sim.calculate("uc_maximum_childcare_element_amount", year)[::2]
        rate = 0.70 if year == 2015 else 0.85
        for i, h in enumerate(homes):
            n += 1
            want = min(rate * oracle_costs(h, year), cap[i])
            if abs(el[i] - want) > 0.02:
                wrong += 1
                if len(bad) < 10:
                    bad.append(f"ZE {year} {h} got {el[i]:.2f} want {want:.2f}"[:390])
    pytest.fail("\n".join([f"ZTOT element rule checked {n} wrong {wrong}"] + bad), pytrace=False)


def test_copies():
    L = []
    d = {"age": 17, "date_of_birth": 20080901, "childcare_expenses": 6000}
    def homes(fact):
        f = {} if fact is None else {FACT: fact}
        par = {"age": 35, "employment_income": 14000, "weekly_hours": 35}
        return [("LONDON", [dict(par)], [{"age": 6}, dict(d)], True), ("LONDON", [dict(par)], [{"age": 16, **f}], True)]
    for tag, fact in (("no fact", None), ("fact true in the other home", True), ("fact false in the other home", False)):
        s = build(homes(fact), 2025)
        L.append(f"ZM {tag}: element {s.calculate('uc_childcare_element', 2025)[0]:.2f} uc {s.calculate('universal_credit', 2025)[0]:.2f} net {s.calculate('household_net_income', 2025)[0]:.2f}")
        L.append(f"ZM    clone after: {s.clone().calculate('uc_childcare_element', 2025)[0]:.2f}; clone before: {build(homes(fact), 2025).clone().calculate('universal_credit', 2025)[0]:.2f}; branch {build(homes(fact), 2025).get_branch('q').calculate('universal_credit', 2025)[0]:.2f}")
        for var in ("marginal_tax_rate", "cliff_gap", "cliff_evaluated"):
            try:
                s = build(homes(fact), 2025)
                L.append(f"ZM    {var}: {[round(float(x), 3) for x in s.calculate(var, 2025)][:3]}")
            except Exception as x:
                L.append(f"ZM    {var}: {type(x).__name__} {str(x)[:120]}")
    # one family: two children past 16, the fact entered for one only
    for tag, facts in (("one family, no fact", {}), ("one family, fact for one sibling", {FACT: True})):
        h = [("LONDON", [{"age": 35, "employment_income": 14000, "weekly_hours": 35}], [{"age": 17, "date_of_birth": 20080901, "childcare_expenses": 3000}, {"age": 16, **facts}], True)]
        s = build(h, 2025)
        L.append(f"ZM {tag}: uc {s.calculate('universal_credit', 2025)[0]:.2f}; clone {build(h, 2025).clone().calculate('universal_credit', 2025)[0]:.2f}; mtr {float(build(h, 2025).calculate('marginal_tax_rate', 2025)[0]):.3f}")
    pytest.fail("\n".join(L), pytrace=False)
