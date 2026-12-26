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


def test_drawn():
    rng = random.Random(77003505)
    out, dump, bad = [], [], []
    tot = {"ded_checked": 0, "ded_wrong": 0, "el_checked": 0, "el_wrong": 0, "second_family_moved": 0}
    for year in range(2015, 2031):
        homes = [draw(rng, year) for _ in range(70)]
        sim = build(homes, year)
        v = {x: sim.calculate(x, year) for x in VARS}
        has_uc = sim.calculate("council_tax_reduction_working_age_has_universal_credit", year)
        cap = sim.calculate("uc_maximum_childcare_element_amount", year)
        rate = 0.70 if year == 2015 else 0.85
        for i, h in enumerate(homes):
            row = [v[x][2 * i] if len(v[x]) == 2 * len(homes) else v[x][i] for x in VARS]
            dump += [int(round(float(q))) for q in row]
            if not has_uc[2 * i] and not (year < 2018 and False):
                tot["ded_checked"] += 1
                want = oracle_deduction(h, year)
                if abs(row[2] - want) > 0.02:
                    tot["ded_wrong"] += 1
                    bad.append(f"D {year} {h} got {row[2]:.2f} want {want}")
            if year != 2023:
                tot["el_checked"] += 1
                want = min(rate * oracle_costs(h, year), cap[2 * i])
                if abs(row[0] - want) > 0.02:
                    tot["el_wrong"] += 1
                    if len([b for b in bad if b[0] == "E"]) < 12:
                        bad.append(f"E {year} {h} got {row[0]:.2f} want {want:.2f}")
            if abs(v["uc_childcare_element"][2 * i + 1] - rate * 700) > 0.02:
                tot["second_family_moved"] += 1
    z = base64.b85encode(zlib.compress(np.array(dump, dtype="<i4").tobytes(), 9)).decode()
    lines = ["ZTOT " + str(tot)] + [b[:380] for b in bad[:14]]
    lines += [f"ZD{n:03d}|" + z[k:k + 380] for n, k in enumerate(range(0, len(z), 380))]
    pytest.fail("\n".join(lines), pytrace=False)


def test_scenarios():
    L = []

    def fam(kids, pay=12000, extra=None):
        return ("LONDON", [{"age": 35, "employment_income": pay, "weekly_hours": 35, **(extra or {})}], kids, True)

    def show(name, sim, year=2025, n=2):
        e = sim.calculate("uc_childcare_element", year)[::2]
        u = sim.calculate("universal_credit", year)[::2]
        L.append(f"ZS {name}: element {[round(float(x), 2) for x in e]} uc {[round(float(x), 2) for x in u]}")

    three = {"age": 3, "childcare_expenses": 6000}
    show("no fact", build([fam([three]), fam([{"age": 16}])], 2025))
    show("fact in another home", build([fam([three]), fam([{"age": 16, FACT: True}])], 2025))
    show("fact true own 17", build([fam([three, {"age": 17, FACT: True}])], 2025))
    show("fact false own 17", build([fam([three, {"age": 17, FACT: False}])], 2025))
    d = {"age": 17, "date_of_birth": 20080901, "childcare_expenses": 1200}
    homes = [fam([{"age": 6}, d]), fam([{"age": 16, FACT: True}])]
    show("17 by birthday, no fact", build([homes[0], fam([{"age": 16}])], 2025))
    show("17 by birthday, fact elsewhere", build(homes, 2025))
    s = build(homes, 2025)
    show("  same, clone", s.clone())
    s = build(homes, 2025)
    show("  same, branch", s.get_branch("x"))
    r = {"gov.dwp.universal_credit.elements.childcare.coverage_rate": {"2025": 0.5}}
    try:
        s = build(homes, 2025, reform=r)
        show("  same, reform 50%", s)
        show("  same, its baseline", s.baseline)
    except Exception as x:
        L.append(f"ZS reform failed {type(x).__name__} {str(x)[:200]}")
    d6 = {"age": 17, "date_of_birth": 20090901, "childcare_expenses": 1200}
    for tag, two in [("no fact", {"age": 16}), ("fact 2025 elsewhere, read 2026", {"age": 16, FACT: True})]:
        s = build([fam([{"age": 6}, {**d6, "age": 16}]), fam([two])], 2025)
        show("16 yr old " + tag, s, 2025)
        show("   and in 2026", s, 2026)
    # one parent, second family in the same home; costs on adults of several kinds
    show("costs on partner 30 of 55", build([("LONDON", [{"age": 55, "employment_income": 12000, "weekly_hours": 35}, {"age": 30, "employment_income": 9000, "weekly_hours": 35, "childcare_expenses": 6000}], [{"age": 5}], True)], 2025))
    show("costs on partner 30 of 40", build([("LONDON", [{"age": 40, "employment_income": 12000, "weekly_hours": 35}, {"age": 30, "employment_income": 9000, "weekly_hours": 35, "childcare_expenses": 6000}], [{"age": 5}], True)], 2025))
    for region, pay, kid in [("WALES", 31000, {"age": 3, FOSTER: True, "childcare_expenses": 6000}), ("SCOTLAND", 32500, {"age": 3, FOSTER: True, "childcare_expenses": 6000}), ("WALES", 41500, {"age": 17, "childcare_expenses": 15000}), ("SCOTLAND", 43000, {"age": 17, "childcare_expenses": 15000}), ("SCOTLAND", 43000, {"age": 17, "childcare_expenses": 13600}),]:
        s = build([(region, [{"age": 35, "employment_income": pay, "weekly_hours": 35}], [{"age": 6, "childcare_expenses": 2000}, kid], True)], 2025)
        L.append(f"ZC {region} {pay} {kid}: uc {s.calculate('universal_credit', 2025)[0]:.2f} ded {s.calculate(VARS[2], 2025)[0]:.2f} ctr {s.calculate(VARS[3], 2025)[0]:.2f}")
    # 15,600 row: Welsh / Scottish, disabled child by route
    for region in ("WALES", "SCOTLAND"):
        for dis in ({}, {"is_disabled_for_benefits": True}, {"pip_dl_category": "STANDARD"}, {"pip_m_category": "STANDARD"}, {"dla_m_category": "LOWER"}, {"is_blind": True}):
            s = build([(region, [{"age": 35, "employment_income": 43000, "weekly_hours": 35}], [{"age": 6, "childcare_expenses": 2000}, {"age": 16, "date_of_birth": 20081201, "childcare_expenses": 5000, **dis}], False)], 2025)
            L.append(f"ZC {region} 16 born 1 Dec 2008 {dis}: ded {s.calculate(VARS[2], 2025)[0]:.2f}")
    pytest.fail("\n".join(L), pytrace=False)
