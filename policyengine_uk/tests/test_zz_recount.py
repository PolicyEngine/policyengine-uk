"""Recount: UC and Tax-Free Childcare totals, main and change, beside the law."""

import datetime
import json
import os
import random
import subprocess
import sys
import tempfile
from collections import Counter

MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
PAID_ONLY = False  # whether the childcare limit counts only children with costs
DISCOUNT = 0  # Warm Home Discount before 2025-26, for a home that passes the property test
SEED = int(os.environ.get("RECOUNT_SEED", "11"))
CONFIGS = int(os.environ.get("RECOUNT_CONFIGS", "190"))
FORGO = "forgoes_universal_credit_for_tax_free_childcare"
LISTED = [
    "universal_credit",
    "tax_free_childcare",
    "cost_of_living_means_tested_payment",
    "scottish_child_payment",
    "winter_heating_payment",
    "northern_ireland_energy_payment",
    "council_tax_reduction",
    "warm_home_discount",
]
MORE = ["household_net_income", "best_start_grant", "best_start_foods"]
PARTS = [
    "uc_maximum_amount",
    "uc_childcare_element",
    "uc_housing_costs_element",
    "uc_unearned_income",
    "uc_earned_income_before_work_allowance",
    "uc_benefit_cap_reduction",
    "uc_individual_disabled_child_element",
    "uc_individual_severely_disabled_child_element",
    "uc_childcare_element_eligible_children",
    "universal_credit_pre_benefit_cap",
]

# ---- the law's amounts, a month ----------------------------------------
SA = {2021: (324.84, 509.91), 2022: (334.91, 525.72), 2023: (368.74, 578.82)}
CHILD = {2021: (282.50, 237.08), 2022: (290.00, 244.58), 2023: (315.00, 269.58)}
DIS = {
    2017: (126.11, 372.30), 2018: (126.11, 383.86), 2019: (126.11, 392.08),
    2020: (128.25, 400.29), 2021: (128.89, 402.41), 2022: (132.89, 414.88),
    2023: (146.31, 456.89), 2024: (156.11, 487.58), 2025: (158.76, 495.87),
    2026: (164.79, 514.71),
}
NMW = {2021: 8.91, 2022: 9.50, 2023: 10.42}
PT_WEEK = {2021: 184, 2022: 190, 2023: 242}
AN = {2021: (0.12, 0.02), 2022: (0.1325, 0.0273), 2023: (0.12, 0.02)}


def cc_cap(y, m, n):
    new = y > 2023 or (y == 2023 and m >= 2)
    return (950.92, 1630.15)[n > 1] if new else (646.35, 1108.04)[n > 1]


def allowance(y, m, housing):
    if y == 2021:
        return ((335, 557) if m >= 7 else (293, 515))[not housing]
    return {2022: (344, 573), 2023: (379, 631)}[y][not housing]


def taper(y, m):
    return 0.63 if y == 2021 and m < 7 else 0.55


def ni_month(y, m, pay):
    """Class 1 primary contributions on a year's pay paid in equal months."""
    g, uel = pay / 12, 4189
    if y == 2021:
        pt, a, b = 797, 0.12, 0.02
    elif y == 2022:
        pt = 823 if m < 3 else 1048
        a, b = (0.1325, 0.0325) if m < 7 else (0.12, 0.02)
    else:
        pt, a, b = 1048, (0.12 if m < 9 else 0.10), 0.02
    return a * max(min(g, uel) - pt, 0) + b * max(g - uel, 0)


def ni_april(y, pay):
    pt, uel = PT_WEEK[y] * 52, 967 * 52
    return AN[y][0] * max(min(pay, uel) - pt, 0) + AN[y][1] * max(pay - uel, 0)


def income_tax(y, pay, scot):
    t = max(pay - 12570, 0)
    if not scot:
        return 0.2 * min(t, 37700) + 0.4 * max(t - 37700, 0)
    tops = {2021: (2097, 12726, 31092), 2022: (2162, 13118, 31092),
            2023: (2162, 13118, 31092)}[y]
    rates = (0.19, 0.20, 0.21, 0.42 if y == 2023 else 0.41)
    lo, tax = 0, 0
    for top, r in zip(tops + (1e9,), rates):
        tax += r * max(min(t, top) - lo, 0)
        lo = top
    return tax


def kids_disabled(h):
    return [k["dis"] in ("MIDDLE", "HIGHER", "LOWER") or k.get("mob") or k.get("pip")
            for k in h["kids"]]


def base_month(h, y, he):
    """The maximum award for a month, without childcare or the uplift."""
    b = SA[y][len(h["adults"]) > 1] + he / 12
    oldest_first = sorted(k["age"] for k in h["kids"])[::-1]
    for i, a in enumerate(oldest_first):
        b += CHILD[y][0 if i == 0 and y - a < 2017 else 1]
    for k in h["kids"]:
        b += {"HIGHER": DIS[y][1], "MIDDLE": DIS[y][0]}.get(k["dis"], 0)
    return b


def award_months(h, y, he):
    scot = h["region"] == "SCOTLAND"
    b = base_month(h, y, he)
    cost = sum(k["cc"] for k in h["kids"])
    n = sum(k["cc"] > 0 or not PAID_ONLY for k in h["kids"])
    tax = sum(income_tax(y, p, scot) for _, p in h["adults"])
    pay = sum(p for _, p in h["adults"])
    out = []
    for m in range(12):
        most = b + min(0.85 * cost / 12, cc_cap(y, m, n) if n else 0)
        if y == 2021 and m < 6:
            most += 86.67
        ni = sum(ni_month(y, m, p) for a, p in h["adults"] if a < 66)
        earned = (pay - tax) / 12 - ni
        out.append(max(most - taper(y, m) * max(earned - allowance(y, m, he > 0), 0), 0))
    return out


def award_april(h, y, he):
    """My sum on April's rates, to set beside the model's award."""
    scot = h["region"] == "SCOTLAND"
    cost = sum(k["cc"] for k in h["kids"])
    n = sum(k["cc"] > 0 or not PAID_ONLY for k in h["kids"])
    cc = sum(min(0.85 * cost / 12, cc_cap(y, m, n) if n else 0) for m in range(12))
    most = 12 * base_month(h, y, he) + cc + (520.02 if y == 2021 else 0)
    earned = sum(p - income_tax(y, p, scot) - (ni_april(y, p) if a < 66 else 0)
                 for a, p in h["adults"])
    return max(most - taper(y, 0) * max(earned - 12 * allowance(y, 0, he > 0), 0), 0)


def share(y, age, disabled):
    """The share of the year in which the top-up is open to a child born 5 May."""
    last = y - age + (16 if disabled else 11)
    day = datetime.date(last, 9, 1)
    day += datetime.timedelta(days=(5 - day.weekday()) % 7)  # that week's Saturday
    a, b = datetime.date(y, 4, 6), datetime.date(y + 1, 4, 6)
    return max((min(day + datetime.timedelta(days=1), b) - a).days, 0) / (b - a).days


def top_up(h, y):
    if y in NMW and any(p < 16 * 52 * NMW[y] or p > 100_000 for _, p in h["adults"]):
        return 0
    return sum(min(0.2 * k["cc"], 4000 if d else 2000) * share(y, k["age"], d)
               for k, d in zip(h["kids"], kids_disabled(h)))


def scottish(h, y, on):
    if h["region"] != "SCOTLAND" or y not in (2021, 2022, 2023):
        return 0
    total = 0
    for w in range(52):
        if not on[min(int(7 * w / 30.4375), 11)]:
            continue
        for k in h["kids"]:
            a = k["age"]
            if y == 2021:
                total += 10 * (a < 6)
            elif y == 2022:
                total += (20 * (a < 6)) if w < 32 else 25 * (a < 16)
            else:
                total += 25 * (a < 16)
    return total


def follow(h, y, months, winter=True):
    """What the award brings, on the dates that decide each payment."""
    on = [x >= 0.01 for x in months]
    f = dict.fromkeys(LISTED[2:], 0)
    if y == 2022:
        f["cost_of_living_means_tested_payment"] = 326 * on[0] + 324 * on[4]
    if y == 2023:
        f["cost_of_living_means_tested_payment"] = 301 * winter * any(on) + 300 * on[4] + 299 * on[7]
    f["scottish_child_payment"] = scottish(h, y, on)
    if h["region"] == "SCOTLAND" and y > 2021 and any(kids_disabled(h)):
        f["winter_heating_payment"] = {2022: 50, 2023: 55.05}[y] * on[7]
    if h["region"] == "NORTHERN_IRELAND" and y == 2021:
        f["northern_ireland_energy_payment"] = 200 * on[8]
    if h["region"] not in ("SCOTLAND", "NORTHERN_IRELAND") and y > 2021:
        f["warm_home_discount"] = DISCOUNT * on[4]
    return f


# ---- homes -------------------------------------------------------------
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def config(rng, y):
    kind = rng.choices(["lone", "couple", "mixed"], [48, 36, 16])[0]
    n = rng.choice([1, 1, 2])
    kids = [dict(age=rng.randint(1, 15), dis=rng.choices(
        ["NONE", "MIDDLE", "HIGHER"], [40, 38, 22])[0], cc=0) for _ in range(n)]
    if all(k["age"] > 11 and k["dis"] == "NONE" for k in kids):
        kids[0]["dis"] = rng.choice(["MIDDLE", "HIGHER"])
    cost = rng.choice([1500, 2250, 3000, 4000, 5000, 6500, 8000, 10000, 12000, 14000, 17000])
    if n == 1:
        kids[0]["cc"] = cost
    else:
        s = rng.choice([0, 0.3, 0.5, 0.7, 1])
        kids[0]["cc"], kids[1]["cc"] = round(cost * s), cost - round(cost * s)
    low = 16 * 52 * NMW[y]
    second = round(rng.uniform(low + 60, rng.choice([13000, 24000])))
    age = rng.randint(27, 50)
    adults = [[age, 0]]
    if kind == "couple":
        adults.append([rng.randint(27, 50), second])
    if kind == "mixed":
        adults = [[68, 0], [55, second]] if rng.random() < 0.5 else [[55, 0], [68, second]]
    return dict(kind=kind, region=rng.choice(REGIONS), adults=adults, kids=kids,
                rent=rng.choice([0, 0, 600, 900, 1300]) * 12)


def with_pay(h, pay):
    h = json.loads(json.dumps(h))
    h["adults"][0][1] = round(pay, 2)
    return h


def law_gap(h, y, he, winter=True):
    months = award_months(h, y, he)
    return sum(months) + sum(follow(h, y, months, winter).values()) - top_up(h, y)


def pays_near_line(h, y, he, rng):
    def line(home):
        low, high = 16 * 52 * NMW[y] + 5, 99_000
        if law_gap(with_pay(home, low), y, he) <= 0 or top_up(with_pay(home, low), y) == 0:
            return None
        if law_gap(with_pay(home, high), y, he) > 0:
            return None
        for _ in range(40):
            mid = (low + high) / 2
            if law_gap(with_pay(home, mid), y, he) > 0:
                low = mid
            else:
                high = mid
        return low
    at = line(h)
    if at is None:
        return [rng.uniform(16 * 52 * NMW[y] + 10, 99_000) for _ in range(5)]
    steps = [-1500, -1000, -650, -400, -250, -150, -80, -30, -5, 5, 30, 80, 150, 250, 400, 650, 1000, 1500]
    pays = [at + s for s in steps] + [rng.uniform(at - 7000, at + 4000) for _ in range(5)]
    plain = json.loads(json.dumps(h))
    for k in plain["kids"]:
        k["dis"] = "NONE"
    other = line(plain)
    if other is not None:
        pays += [other + s for s in (-500, -100, 100, 500)]
    return [p for p in pays if 16 * 52 * NMW[y] + 1 < p < 99_900]


def random_home(rng, y):
    couple = rng.random() < 0.5
    adults = [[rng.randint(19, 60), rng.choice([0, rng.uniform(3000, 30000), rng.uniform(15000, 70000), rng.uniform(15000, 90000)])]]
    if couple:
        adults.append([rng.randint(19, 60), rng.choice([0, rng.uniform(3000, 30000), rng.uniform(9000, 40000)])])
        if rng.random() < 0.15:
            adults[rng.randint(0, 1)][0] = rng.randint(67, 74)
    adults = [[a, round(p)] for a, p in adults]
    kids = []
    for _ in range(rng.choice([1, 1, 2, 2, 3])):
        a = rng.randint(1, 16)
        k = dict(age=a, dis="NONE", cc=round(rng.choice([0, rng.uniform(500, 6000), rng.uniform(3000, 17000)])) if a < 16 else 0)
        r = rng.random()
        if a >= 16:
            if r < 0.5:
                k["pip"] = rng.choice(["STANDARD", "ENHANCED"])
        elif r < 0.6:
            k["dis"] = rng.choice(["LOWER", "MIDDLE", "HIGHER"])
        elif r < 0.7:
            k["mob"] = rng.choice(["LOWER", "HIGHER"])
        kids.append(k)
    return dict(kind="random", region=rng.choice(REGIONS + ["WEST_MIDLANDS"]), adults=adults, kids=kids,
                rent=rng.choice([0, 0, 500, 800, 1200]) * 12, sp=rng.choice([0, 0, 5000, 9000]))


def edge_config(rng, y):
    mixed = rng.random() < 0.6
    region = rng.choice(REGIONS[:4]) if mixed else rng.choice(["SCOTLAND", "WALES", "WALES", "NORTH_EAST"])
    kids = [dict(age=rng.choice([3, 8, 10, 12, 13, 14, 15]), dis=rng.choices(["NONE", "MIDDLE", "HIGHER"], [20, 60, 20])[0], cc=rng.choice([500, 1000, 1500, 2500, 4000, 6000]))]
    if rng.random() < 0.35:
        kids.append(dict(age=rng.randint(1, 15), dis="NONE", cc=0))
    adults = [[rng.randint(28, 50), 0]]
    second = round(rng.uniform(11_500, 16_000))
    if mixed:
        adults = [[70, 0], [55, second]] if rng.random() < 0.5 else [[55, 0], [70, second]]
    elif rng.random() < 0.5:
        adults.append([35, second])
    return dict(kind="edge-mixed" if mixed else "edge", region=region, adults=adults, kids=kids, rent=0, ct=rng.choice([1700, 2500, 3500]))


def simulate(homes, y, names, choice=None, persons=()):
    import numpy as np
    from policyengine_uk import Simulation

    people, units, houses = {}, {}, {}
    for i, h in enumerate(homes):
        ms = []
        for j, (age, pay) in enumerate(h["adults"]):
            p = dict(age=age, employment_income=pay, is_parent=True, is_claimant_or_partner=True,
                     hours_worked=1900 if pay > 0 else 0, would_claim_marriage_allowance=False)
            if age >= 66 and h.get("sp"):
                p["state_pension_reported"] = h["sp"]
            people[f"p{i}_{j}"] = p
            ms.append(f"p{i}_{j}")
        for j, k in enumerate(h["kids"]):
            p = dict(age=k["age"], date_of_birth=(y - k["age"]) * 10_000 + 505, is_parent=False,
                     is_claimant_or_partner=False, childcare_expenses=k["cc"])
            if k["dis"] != "NONE":
                p["dla_sc_category"] = k["dis"]
            if k.get("mob"):
                p["dla_m_category"] = k["mob"]
            if k.get("pip"):
                p["pip_dl_category"] = k["pip"]
            if k["age"] >= 16:
                p["current_education"] = "UPPER_SECONDARY"
            people[f"c{i}_{j}"] = p
            ms.append(f"c{i}_{j}")
        b = {"members": ms}
        if choice is not None:
            b[FORGO] = {y: choice}
        units[f"b{i}"] = b
        house = dict(region=h["region"], rent=h["rent"], would_receive_warm_home_discount=True,
                     tenure_type="RENT_PRIVATELY" if h["rent"] else "OWNED_OUTRIGHT")
        if h["region"] != "NORTHERN_IRELAND":
            house["council_tax"] = h.get("ct", 1700)
        houses[f"h{i}"] = {"members": ms, **{k: {y: v} for k, v in house.items()}}
    people = {n: {k: {y: v} for k, v in p.items()} for n, p in people.items()}
    sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
    out = {n: [float(x) for x in np.asarray(sim.calculate(n, y, map_to="household"), dtype=np.float64)] for n in names}
    if persons:
        where = [i for i, h in enumerate(homes) for _ in h["adults"] + h["kids"]]
        for n in persons:
            lists = [[] for _ in homes]
            for i, x in zip(where, np.asarray(sim.calculate(n, y), dtype=np.float64)):
                lists[i].append(float(x))
            out["person_" + n] = lists
    return out


def worker(mode, y, folder, tree):
    import policyengine_uk

    y = int(y)
    assert os.path.realpath(policyengine_uk.__file__).startswith(os.path.realpath(tree) + "/"), policyengine_uk.__file__
    path = f"{folder}/{mode.split('-')[0]}-{y}"
    if mode == "near-homes":
        rng = random.Random(SEED * 10_000 + y)
        base = [config(rng, y) for _ in range(CONFIGS)]
        he = simulate([with_pay(h, 9800 if len(h["adults"]) == 1 else 9000) for h in base], y, ["uc_housing_costs_element"], False)["uc_housing_costs_element"]
        homes = [dict(with_pay(h, p), he=e, cfg=i) for i, (h, e) in enumerate(zip(base, he)) for p in pays_near_line(h, y, e, rng)]
        json.dump(homes, open(path + ".homes", "w"))
        return
    if mode == "edge-homes":
        rng = random.Random(SEED * 30_000 + y)
        base = [edge_config(rng, y) for _ in range(45)]
        grid = [9_000 + 1_500 * g for g in range(28)]
        flat = [with_pay(h, p) for h in base for p in grid]
        up = simulate(flat, y, ["universal_credit_pre_benefit_cap"], False)["universal_credit_pre_benefit_cap"]
        homes = []
        for i, h in enumerate(base):
            a = up[i * len(grid): (i + 1) * len(grid)]
            for g in range(len(grid) - 1):
                if a[g] > 0 and a[g + 1] <= 0 and g > 0 and a[g - 1] > a[g]:
                    slope = (a[g - 1] - a[g]) / 1_500
                    nil = grid[g] + a[g] / slope
                    homes += [with_pay(h, nil - x / slope) for x in (15, 50, 100, 170, 250, 340, 450, 600, 800, 1100, 1500, 2000)]
                    break
        json.dump([h for h in homes if h["adults"][0][1] > 0], open(path + ".homes", "w"))
        return
    if mode == "rand-homes":
        rng = random.Random(SEED * 20_000 + y)
        json.dump([random_home(rng, y) for _ in range(120)], open(path + ".homes", "w"))
        return
    homes = json.load(open(path + ".homes"))
    kind = mode.split("-")[1]
    if kind == "main":
        out = simulate(homes, y, LISTED + MORE + [FORGO])
    elif kind == "change":
        out = simulate(homes, y, LISTED + MORE + [FORGO])
    elif kind == "claim":
        out = simulate(homes, y, LISTED + MORE + PARTS, False, ("ni_class_1_employee",))
    else:
        out = simulate(homes, y, LISTED + MORE, True)
    json.dump(out, open(f"{path}.{kind}", "w"))


def months_from_model(h, y, U, i):
    """For a home drawn at random: the model's maximum and earnings, with each
    month's rates and my contributions."""
    he, cc = U["uc_housing_costs_element"][i], U["uc_childcare_element"][i]
    cost = sum(k["cc"] for k in h["kids"])
    n = int(U["uc_childcare_element_eligible_children"][i])
    base = (U["uc_maximum_amount"][i] - cc - (520.02 if y == 2021 else 0)) / 12
    if U["uc_maximum_amount"][i] <= 0:
        return [0] * 12
    ni = U["person_ni_class_1_employee"][i]
    adults = h["adults"]
    earned = U["uc_earned_income_before_work_allowance"][i] + sum(ni[: len(adults)])
    out = []
    for m in range(12):
        most = base + (86.67 if y == 2021 and m < 6 else 0) + (min(0.85 * cost / 12, cc_cap(y, m, n)) if cc > 0 else 0)
        e = earned / 12 - sum(ni_month(y, m, p) for (a, p), x in zip(adults, ni) if a < 66)
        out.append(max(most - U["uc_unearned_income"][i] / 12 - taper(y, m) * max(e - allowance(y, m, he > 0), 0), 0))
    return out


def judge(folder, y, near, winter=True, name="rand"):
    path = f"{folder}/{'near' if near else name}-{y}"
    homes = json.load(open(path + ".homes"))
    M, C, U, F = [json.load(open(f"{path}.{k}")) for k in ("main", "change", "claim", "topup")]
    rows = []
    for i, h in enumerate(homes):
        def vec(S):
            return {n: S[n][i] for n in LISTED + ["household_net_income"]}
        m, c, u, f = map(vec, (M, C, U, F))

        def rest(v):
            return v["household_net_income"] - sum(v[n] for n in LISTED[:-1])
        r0 = rest(f)
        monthly = y in (2021, 2022, 2023)
        if near:
            months = award_months(h, y, h["he"])
        elif monthly:
            months = months_from_model(h, y, U, i)
        else:
            months = [u["universal_credit"] / 12] * 12
        cap = U["uc_benefit_cap_reduction"][i]
        award = max(sum(months) - cap, 0)
        tl = top_up(h, y) if near else f["tax_free_childcare"]
        own_tl = top_up(h, y) if (f["tax_free_childcare"] > 0 and y > 2017) else f["tax_free_childcare"]
        if not near and y > 2017:
            tl = own_tl
        lc = dict(u, universal_credit=award)
        if monthly:
            fo = follow(h, y, months, winter)
            for n in fo:
                if n == "council_tax_reduction":
                    continue
                lc[n] = fo[n]
                if not near and n == "winter_heating_payment":
                    lc[n] = max(fo[n], u[n] if months[7] >= 0.01 else 0)
        lc["tax_free_childcare"] = 0
        lf = dict(f, tax_free_childcare=tl)
        if near:
            for n in LISTED[2:6] + ["warm_home_discount"]:
                lf[n] = 0
        if award < 0.01:
            lc = dict(lf, tax_free_childcare=0)
        tot = lambda v: sum(v[n] for n in LISTED)
        Lc, Lf = tot(lc) + (rest(u) - r0 if award >= 0.01 else 0), tot(lf)
        pick = lc if Lc >= Lf or tl < 0.01 else lf
        if tl < 0.01:
            Lf = min(Lf, Lc)  # no choice between two claims: the claim stands
        L = dict(listed=tot(pick), wide=max(Lc, Lf))
        T = {k: dict(listed=tot(v), wide=tot(v) + rest(v) - r0) for k, v in (("m", m), ("c", c))}
        ch = lambda v: "C" if v["universal_credit"] > 0.005 else "T" if v["tax_free_childcare"] > 0.005 else "N"
        rows.append(dict(i=i, y=y, h=h, m=m, c=c, u=u, f=f, L=L, T=T, lead=Lc - Lf, award=award, months=months, tl=tl, own_tl=own_tl,
                         pick=pick, law=ch(pick), cm=ch(m), cc=ch(c), fm=M[FORGO][i], fc=C[FORGO][i],
                         dis=U["uc_individual_disabled_child_element"][i] + U["uc_individual_severely_disabled_child_element"][i],
                         pre=U["universal_credit_pre_benefit_cap"][i]))
    return rows


def describe(r):
    h = r["h"]
    who = "+".join(f"{a}y {p:.0f}" for a, p in h["adults"])
    kids = " ".join(f"{k['age']}{k['dis'][0]}{('m' + k['mob'][0]) if k.get('mob') else ''}{('p' + k['pip'][0]) if k.get('pip') else ''}/{k['cc']}" for k in h["kids"])
    s = lambda v: "/".join(f"{v[n]:.0f}" for n in LISTED)
    return (f"{r['y']} {h['region'][:6]} {who} [{kids}] r{h['rent']} M {s(r['m'])}={r['T']['m']['listed']:.0f} C {s(r['c'])}={r['T']['c']['listed']:.0f} "
            f"L {s(r['pick'])}={r['L']['listed']:.0f} wide {r['T']['m']['wide']:.0f},{r['T']['c']['wide']:.0f},{r['L']['wide']:.0f} lead {r['lead']:.0f} net {r['c']['household_net_income'] - r['m']['household_net_income']:.0f} U {r['u']['universal_credit']:.0f} mo {min(r['months']):.0f}-{max(r['months']):.0f}")


def summary(rows, name, show, say):
    moved = [r for r in rows if any(abs(r["m"][n] - r["c"][n]) > 0.01 for n in LISTED + ["household_net_income"])]
    say(f"## {name}: homes {len(rows)}, move {len(moved)}, law lead within 100/300/1000: " + "/".join(str(sum(abs(r["lead"]) <= x for r in rows)) for x in (100, 300, 1000))
        + f"; law C/T/N {[sum(r['law'] == x for r in rows) for x in 'CTN']}; main {[sum(r['cm'] == x for r in rows) for x in 'CTN']}; change {[sum(r['cc'] == x for r in rows) for x in 'CTN']}")
    for key in ("listed", "wide"):
        def further(r):
            return abs(r["T"]["c"][key] - r["L"][key]) - abs(r["T"]["m"][key] - r["L"][key])
        worse = sorted([r for r in rows if further(r) > 0.05], key=further, reverse=True)
        near = [r for r in rows if further(r) < -0.05]
        say(f"  {key}: further >5p {len(worse)}, >1 {sum(further(r) > 1 for r in worse)}, >10 {sum(further(r) > 10 for r in worse)}, max {further(worse[0]) if worse else 0:.2f}; nearer {len(near)}; "
            f"mean abs gap main {sum(abs(r['T']['m'][key] - r['L'][key]) for r in rows) / len(rows):.1f} change {sum(abs(r['T']['c'][key] - r['L'][key]) for r in rows) / len(rows):.1f}")
        if worse:
            say(f"   by kind {dict(Counter(r['h']['kind'] for r in worse))} by year {dict(Counter(r['y'] for r in worse))}; Council Tax Reduction lower than main in {sum(r['c'][LISTED[6]] < r['m'][LISTED[6]] - 0.01 for r in worse)}; second child without costs in {sum(any(k['cc'] == 0 for k in r['h']['kids']) for r in worse)}; law C {sum(r['law'] == 'C' for r in worse)}")
        for r in (worse if key == "wide" else [])[:show]:
            say(f"   +{further(r):.2f} " + describe(r))
    net = [(r["c"]["household_net_income"] - r["m"]["household_net_income"], r["c"]["household_net_income"] + r["c"]["warm_home_discount"] - r["m"]["household_net_income"] - r["m"]["warm_home_discount"], r) for r in rows]
    b1, b2 = [x for x in net if x[0] < -0.01], [x for x in net if x[1] < -0.01]
    say(f"  below main: net {len(b1)} (most {min([x[0] for x in b1], default=0):.2f}), net+discount {len(b2)} (most {min([x[1] for x in b2], default=0):.2f})")
    for x in sorted(b1, key=lambda x: x[0])[:1]:
        say("   below " + describe(x[2]))
    for n in LISTED[:2]:
        g = [(abs(r["c"][n] - r["pick"][n]) - abs(r["m"][n] - r["pick"][n]), r) for r in rows]
        g = sorted([x for x in g if x[0] > 1], key=lambda x: -x[0])
        say(f"  {n} alone further >1: {len(g)}, most {g[0][0] if g else 0:.2f}" + (" e.g. " + describe(g[0][1]) if g else ""))
    either = sum(any(abs(r["c"][n] - r["pick"][n]) - abs(r["m"][n] - r["pick"][n]) > 1 for n in LISTED[:2]) for r in rows)
    turn = [r for r in moved if r["cm"] == r["law"] != r["cc"]]
    fixed = [r for r in moved if r["cm"] != r["law"] == r["cc"]]
    say(f"  either alone further {either}; right choices turned wrong {len(turn)}, wrong turned right {len(fixed)}; wrong now {sum(r['cc'] != r['law'] for r in rows)} main {sum(r['cm'] != r['law'] for r in rows)}")
    for r in turn[:2]:
        say("   turned " + describe(r))


def test_recount():
    lines = []
    say = lambda s: lines.append(str(s)[:392])
    here = os.getcwd()
    folder = tempfile.mkdtemp()
    tree = f"{folder}/main-tree"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", tree, MAIN], check=True)
    near_years = [2021, 2022, 2023]
    rand_years = list(range(2017, 2031))
    edge_years = list(range(2018, 2031))
    sets = [("near", y) for y in near_years] + [("edge", y) for y in edge_years] + [("rand", y) for y in rand_years]
    first = [(f"{k}-homes", y, here) for k, y in sets]
    second = [(f"{k}-{x}", y, tree if x == "main" else here) for k, y in sets for x in ("main", "change", "claim", "topup")]

    def run_all(jobs, at_once=4):
        jobs, live, bad = list(jobs), [], []
        while jobs or live:
            while jobs and len(live) < at_once:
                mode, y, t = jobs.pop(0)
                log = open(f"{folder}/{mode}-{y}.log", "w")
                live.append((subprocess.Popen([sys.executable, os.path.abspath(__file__), mode, str(y), folder, t], cwd=t, env=dict(os.environ, PYTHONPATH=t), stdout=log, stderr=log), f"{mode}-{y}"))
            p, name = live[0]
            for q in live:
                if q[0].poll() is not None:
                    p, name = q
                    break
            else:
                try:
                    p.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    continue
            live.remove((p, name))
            if p.returncode:
                bad.append(name)
                lines.append(f"FAILED {name}: " + open(f"{folder}/{name}.log").read()[-350:].replace("\n", " | "))
        return bad

    bad = run_all(first) or run_all(second)
    if bad:
        raise AssertionError("\n" + "\n".join(lines[:30]))
    global PAID_ONLY, DISCOUNT
    near = {y: judge(folder, y, True) for y in near_years}
    for y in near_years:
        rows = near[y]
        gaps = [(r["pre"] - award_april(r["h"], y, r["h"]["he"]), r) for r in rows]
        big = max(gaps, key=lambda x: abs(x[0]))
        dg = [r["dis"] - 12 * sum({"HIGHER": DIS[y][1], "MIDDLE": DIS[y][0]}.get(k["dis"], 0) for k in r["h"]["kids"]) for r in rows]
        claim = json.load(open(f"{folder}/near-{y}.claim"))
        alt = [sum(months_from_model(r["h"], y, claim, r["i"])) - sum(r["months"]) for r in rows]
        say(f"# {y}: model award - my April sum >6: {sum(abs(x[0]) > 6 for x in gaps)}, most {big[0]:.2f}; top-up - mine >1: {sum(abs(r['f']['tax_free_childcare'] - r['tl']) > 1 for r in rows)}; disabled amount off {sum(abs(d) > 0.05 for d in dg)}; second monthly sum - mine most {max(alt, key=abs):.2f}; "
            f"{dict(Counter(r['h']['kind'] for r in rows))} {dict(Counter(r['h']['region'][:7] for r in rows))} disabled in {sum(any(kids_disabled(r['h'])) for r in rows)}")
        if abs(big[0]) > 6:
            say("#   " + describe(big[1]))
    for y in near_years:
        summary(near[y], f"near {y}", 3, say)
    summary(judge(folder, 2023, True, winter=False), "near 2023 without the 301", 2, say)

    def short(rows, name):
        g = lambda r: abs(r["T"]["c"]["wide"] - r["L"]["wide"]) - abs(r["T"]["m"]["wide"] - r["L"]["wide"])
        w = sorted([r for r in rows if g(r) > 1], key=g, reverse=True)
        say(f"@ {name}: further >1 {len(w)}" + (f", most {g(w[0]):.2f}, nearer {sum(g(r) < -1 for r in rows)}; {dict(Counter(r['h']['kind'] for r in w))}; one child without costs {sum(any(k['cc'] == 0 for k in r['h']['kids']) for r in w)}; " + describe(w[0]) if w else ""))
    DISCOUNT = 150
    for y in (2022, 2023):
        short(judge(folder, y, True), f"near {y}, law with a 150 discount in England and Wales")
    DISCOUNT, PAID_ONLY = 0, True
    for y in near_years:
        short(judge(folder, y, True), f"near {y}, limit counts only children with costs")
    PAID_ONLY = False
    edge = [r for y in edge_years for r in judge(folder, y, False, name="edge")]
    summary(edge, "edge of nil 2018-2030", 9, say)
    short(judge(folder, 2023, False, winter=False, name="edge"), "edge 2023 without the 301")
    allr = [r for y in rand_years for r in judge(folder, y, False)]
    dg = []
    for r in allr + edge:
        y = r["y"]
        if y in DIS and r["pre"] > 0:
            want = 0
            for k in r["h"]["kids"]:
                if k["dis"] == "HIGHER" or k.get("pip") == "ENHANCED":
                    want += 12 * DIS[y][1]
                elif k["dis"] != "NONE" or k.get("mob") or k.get("pip"):
                    want += 12 * DIS[y][0]
            dg.append((r["dis"] - want, r))
    off = sorted([x for x in dg if abs(x[0]) > 0.6], key=lambda x: -abs(x[0]))
    say(f"# random and edge: disabled child amount checked in {len(dg)} homes to 2026-27, off {len(off)} " + (f"most {off[0][0]:.2f} {describe(off[0][1])}" if off else ""))
    tb = [(r["f"]["tax_free_childcare"] - r["own_tl"], r) for r in allr + edge]
    tm = max(tb, key=lambda x: abs(x[0]))
    say(f"#   top-up - mine >1: {sum(abs(x[0]) > 1 for x in tb)}, most {tm[0]:.2f} {describe(tm[1])[:200]}")
    summary(allr, "random 2017-2030", 4, say)
    short(judge(folder, 2023, False, winter=False), "random 2023 without the 301")
    raise AssertionError("\n" + "\n".join(lines))


if __name__ == "__main__":
    worker(*sys.argv[1:])
