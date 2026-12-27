"""Recount: UC and Tax-Free Childcare totals, main and change, beside the law."""

import datetime
import itertools
import json
import os
import random
import subprocess
import sys
import tempfile
from collections import Counter

MAIN = "6c0385914294ec17b1383a657db6980a1acd464f"
PART = os.environ.get("RECOUNT_PART", "A1")
DECLINES = False  # whether a family with no top-up may also do without the claim
PAID_ONLY = False  # whether the childcare limit counts only children with costs
DISCOUNT = 0  # Warm Home Discount before 2025-26, for a home that passes the property test
SEED = int(os.environ.get("RECOUNT_SEED", "2701"))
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
PERSONS = ("ni_class_1_employee", "uc_individual_child_element", "uc_individual_disabled_child_element", "uc_individual_severely_disabled_child_element")
MORE = ["household_net_income", "best_start_grant", "best_start_foods"]
PARTS = [
    "uc_april_rates_adjustment",
    "uc_counts_the_whole_year",
    "uc_maximum_amount",
    "uc_standard_allowance",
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
# SA: single and couple over 25; CHILD: first and other; WA: with and without housing
SA = {2016: (317.82, 498.89), 2017: (317.82, 498.89), 2018: (317.82, 498.89), 2019: (317.82, 498.89),
      2020: (409.89, 594.04), 2021: (324.84, 509.91), 2022: (334.91, 525.72), 2023: (368.74, 578.82),
      2024: (393.45, 617.60), 2025: (400.14, 628.10), 2026: (424.90, 666.97)}
CHILD = {2016: (277.08, 231.67), 2017: (277.08, 231.67), 2018: (277.08, 231.67), 2019: (277.08, 231.67),
         2020: (281.25, 235.83), 2021: (282.50, 237.08), 2022: (290.00, 244.58), 2023: (315.00, 269.58),
         2024: (333.33, 287.92), 2025: (339.00, 292.81), 2026: (351.88, 303.94)}
DIS = {2016: (126.11, 367.92), 2017: (126.11, 372.30), 2018: (126.11, 383.86), 2019: (126.11, 392.08),
       2020: (128.25, 400.29), 2021: (128.89, 402.41), 2022: (132.89, 414.88), 2023: (146.31, 456.89),
       2024: (156.11, 487.58), 2025: (158.76, 495.87), 2026: (164.79, 514.71)}
WA = {2016: (192, 397), 2017: (192, 397), 2018: (198, 409), 2019: (287, 503), 2020: (292, 512), 2021: (293, 515),
      2022: (344, 573), 2023: (379, 631), 2024: (404, 673), 2025: (411, 684), 2026: (427, 710)}
CAP = {y: (646.35, 1108.04) for y in range(2016, 2024)}
CAP.update({2024: (1014.63, 1739.37), 2025: (1031.88, 1768.94), 2026: (1071.09, 1836.16)})
TABLES = dict(SA=SA, CHILD=CHILD, DIS=DIS, WA=WA, CAP=CAP)
FIRST = True  # whether the first assessment period has last year's rates


def old_first(y):
    """The period from 6 April began before the Monday on which rates change."""
    return FIRST and datetime.date(y, 4, 6).weekday() != 0


def sa(y, m, couple):
    if m == 0 and old_first(y):
        return SA[y - 1][couple]
    return SA[y][couple]


def table(t, y, m, i):
    return t[y - 1][i] if m == 0 and old_first(y) else t[y][i]


NMW = {2021: 8.91, 2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}
PT_WEEK = {2021: 184, 2022: 190, 2023: 242, 2024: 242, 2025: 242}
AN = {2021: (0.12, 0.02), 2022: (0.1325, 0.0273), 2023: (0.12, 0.02), 2024: (0.08, 0.02), 2025: (0.08, 0.02)}


def cc_cap(y, m, n):
    if y == 2023:
        return (950.92, 1630.15)[n > 1] if m >= 2 else (646.35, 1108.04)[n > 1]
    if y == 2024 and m == 0 and old_first(y):
        return (950.92, 1630.15)[n > 1]
    return table(CAP, y, m, n > 1)


def allowance(y, m, housing):
    i = not housing
    if y == 2021 and m >= 7 or y == 2022 and m == 0 and old_first(y):
        return (335, 557)[i]
    return table(WA, y, m, i)


def taper(y, m):
    if y == 2017 and m == 0 and FIRST:
        return 0.65
    return 0.63 if y < 2021 or (y == 2021 and m < 7) else 0.55


def ni_month(y, m, pay):
    """Class 1 primary contributions on a year's pay paid in equal months."""
    g, uel = pay / 12, 4189
    if y == 2021:
        pt, a, b = 797, 0.12, 0.02
    elif y == 2022:
        pt = 823 if m < 3 else 1048
        a, b = (0.1325, 0.0325) if m < 7 else (0.12, 0.02)
    elif y == 2023:
        pt, a, b = 1048, (0.12 if m < 9 else 0.10), 0.02
    else:
        pt, a, b = 1048, 0.08, 0.02
    return a * max(min(g, uel) - pt, 0) + b * max(g - uel, 0)


def ni_april(y, pay):
    pt, uel = PT_WEEK[y] * 52, 967 * 52
    return AN[y][0] * max(min(pay, uel) - pt, 0) + AN[y][1] * max(pay - uel, 0)


def income_tax(y, pay, scot):
    t = max(pay - 12570, 0)
    if not scot:
        return 0.2 * min(t, 37700) + 0.4 * max(t - 37700, 0)
    tops = {2021: (2097, 12726, 31092), 2022: (2162, 13118, 31092), 2023: (2162, 13118, 31092),
            2024: (2306, 13991, 31092, 62430), 2025: (2827, 14921, 31092, 62430)}[y]
    rates = (0.19, 0.20, 0.21, 0.42 if y >= 2023 else 0.41, 0.45)
    lo, tax = 0, 0
    for top, r in zip(tops + (1e9,), rates):
        tax += r * max(min(t, top) - lo, 0)
        lo = top
    return tax


def kids_disabled(h):
    return [k["dis"] in ("MIDDLE", "HIGHER", "LOWER") or k.get("mob") or k.get("pip")
            for k in h["kids"]]


def base_month(h, y, he, m=5):
    """The maximum award for a month, without childcare or the uplift of 2021."""
    b = sa(y, m, len(h["adults"]) > 1) + he / 12
    if y == 2021 and m == 0 and old_first(y):
        b -= 86.67  # last year's amount holds the uplift, which is added below
    for i, a in enumerate(sorted(k["age"] for k in h["kids"])[::-1]):
        b += table(CHILD, y, m, 0 if i == 0 and y - a < 2017 else 1)
    for k in h["kids"]:
        if k["dis"] != "NONE":
            b += table(DIS, y, m, k["dis"] == "HIGHER")
    return b


def award_months(h, y, he):
    scot = h["region"] == "SCOTLAND"
    cost = sum(k["cc"] for k in h["kids"])
    n = sum(k["cc"] > 0 or not PAID_ONLY for k in h["kids"])
    tax = sum(income_tax(y, p, scot) for _, p in h["adults"])
    pay = sum(p for _, p in h["adults"])
    out = []
    for m in range(12):
        most = base_month(h, y, he, m) + min(0.85 * cost / 12, cc_cap(y, m, n) if n else 0)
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
    cc = sum(min(0.85 * cost / 12, cc_cap(y, m or (y != 2023), n) if n else 0) for m in range(12))
    most = 12 * base_month(h, y, he) + cc + (520.02 if y == 2021 else 0)
    earned = sum(p - income_tax(y, p, scot) - (ni_april(y, p) if a < 66 else 0)
                 for a, p in h["adults"])
    return max(most - taper(y, 1) * max(earned - 12 * allowance(y, 1, he > 0), 0), 0)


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
    if h["region"] != "SCOTLAND" or y < 2021:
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
                total += {2023: 25, 2024: 26.70, 2025: 27.15}[y] * (a < 16)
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
        f["winter_heating_payment"] = {2022: 50, 2023: 55.05, 2024: 58.75, 2025: 59.75}[y] * on[7]
    if h["region"] == "NORTHERN_IRELAND" and y == 2021:
        f["northern_ireland_energy_payment"] = 200 * on[8]
    if h["region"] not in ("SCOTLAND", "NORTHERN_IRELAND") and y > 2021:
        f["warm_home_discount"] = (150 if y >= 2025 else DISCOUNT) * on[4]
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


def high_config(rng):
    """Scotland 2022-23, with a parent who can be above 50,270."""
    h = config(rng, 2022)
    h["region"] = "SCOTLAND"
    if h["kind"] == "mixed":
        h["kind"], h["adults"] = "couple", [[41, 0], [38, round(rng.uniform(8000, 16000))]]
    if rng.random() < 0.6 and len(h["kids"]) == 1:
        h["kids"].append(dict(age=rng.randint(1, 15), dis=rng.choice(["NONE", "MIDDLE", "HIGHER"]), cc=rng.choice([0, 3000, 8000])))
    h["rent"] = rng.choice([0, 600, 900, 1300, 1300]) * 12
    return h


def pays_where_awards_end(h, y, he):
    pays = []
    for m in (0, 1, 4, 7, 11):
        low, high = 20_000, 99_900
        if award_months(with_pay(h, low), y, he)[m] <= 0:
            continue
        for _ in range(35):
            mid = (low + high) / 2
            low, high = (mid, high) if award_months(with_pay(h, mid), y, he)[m] > 0 else (low, mid)
        pays += [low + d for d in (-350, -120, -30, 30, 120)]
    return pays


def fixed(region, pay, age, dis, cc, **k):
    return dict(dict(kind="fixed", region=region, adults=[[39, pay]], kids=[dict(age=age, dis=dis, cc=cc)], rent=0), **k)


FIXED = [
    (2026, "top-up opened", fixed("LONDON", 62000, 13, "MIDDLE", 6000)),
    (2026, "larger top-up", fixed("LONDON", 80000, 5, "MIDDLE", 15000)),
    (2026, "award raised", fixed("LONDON", 30000, 8, "MIDDLE", 3000)),
    (2026, "award instead of top-up", fixed("LONDON", 46000, 8, "MIDDLE", 10000)),
    (2026, "top-up instead of award", fixed("LONDON", 62000, 13, "MIDDLE", 20000)),
    (2021, "half a year of each", fixed("LONDON", 41000, 8, "MIDDLE", 10000)),
    (2026, "student's grant kept", fixed("LONDON", 14000, 13, "MIDDLE", 5200, kind="student", claims=False)),
    (2026, "Scotland with Scottish Child Payment", fixed("SCOTLAND", 68000, 13, "MIDDLE", 20000)),
    (2021, "Scotland, half a year of each", fixed("SCOTLAND", 41000, 4, "MIDDLE", 10000)),
]
NAMED = [
    (2025, dict(region="WALES", adults=[[70, 19522], [55, 15561]], kids=[dict(age=3, dis="MIDDLE", cc=1000)], rent=0, ct=3500)),
    (2019, dict(region="WALES", adults=[[35, 17080], [35, 15069]], kids=[dict(age=8, dis="MIDDLE", cc=6000)], rent=0, ct=1700)),
    (2019, dict(region="WALES", adults=[[35, 17080], [35, 15069]], kids=[dict(age=8, dis="MIDDLE", cc=6000)], rent=0, ct=2500)),
    (2019, dict(region="WALES", adults=[[35, 17080], [35, 15069]], kids=[dict(age=8, dis="MIDDLE", cc=6000)], rent=0, ct=3500)),
    (2021, dict(region="LONDON", adults=[[55, 8823], [68, 23115]], kids=[dict(age=12, dis="MIDDLE", cc=4000)], rent=0)),
    (2021, dict(region="NORTH_EAST", adults=[[68, 15214], [55, 11600]], kids=[dict(age=1, dis="MIDDLE", cc=3000)], rent=0)),
    (2022, dict(region="SCOTLAND", adults=[[31, 81647]], kids=[dict(age=4, dis="MIDDLE", cc=10000), dict(age=9, dis="NONE", cc=0)], rent=7200)),
    (2023, dict(region="WALES", adults=[[27, 95484]], kids=[dict(age=9, dis="MIDDLE", cc=0), dict(age=4, dis="MIDDLE", cc=17000)], rent=15600)),
]


def student_home(rng, y):
    age = rng.randint(11, 16)
    old = dict(age=age, dis="NONE", cc=rng.choice([0, 1500, 2600, 5200, 8000, 12000]), sen=age >= 15 and rng.random() < 0.6)
    if age == 16 and rng.random() < 0.6:
        old["pip"] = rng.choice(["STANDARD", "ENHANCED"])
    elif rng.random() < 0.15:
        old["mob"] = rng.choice(["LOWER", "HIGHER"])
    else:
        old["dis"] = rng.choice(["LOWER", "MIDDLE", "MIDDLE", "HIGHER"])
    kids = [old]
    if rng.random() < 0.85:
        kids.append(dict(age=rng.choice([1, 3, 5, 7, 9, 10, 11]), dis=rng.choice(["NONE", "NONE", "NONE", "MIDDLE"]), cc=rng.choice([0, 0, 1500, 4000, 8000])))
    low = 16 * 52 * NMW[y]
    adults = [[rng.randint(25, 45), round(rng.choice([rng.uniform(low + 20, 19_000), rng.uniform(low + 20, 27_000), rng.uniform(2000, low)]))]]
    if rng.random() < 0.3:
        adults.append([rng.randint(25, 45), round(rng.uniform(low + 20, 14_500))])
    return dict(kind="student", region=rng.choice(["LONDON", "NORTH_EAST", "WEST_MIDLANDS"]), adults=adults, kids=kids,
                rent=rng.choice([0, 7200, 12000]), claims=rng.random() < 0.4)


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
        elif r < 0.7 and a >= 5:
            k["mob"] = rng.choice(["LOWER", "HIGHER"])
        kids.append(k)
    return dict(kind="random", region=rng.choice(REGIONS + ["WEST_MIDLANDS"]), adults=adults, kids=kids,
                rent=rng.choice([0, 0, 500, 800, 1200]) * 12, sp=rng.choice([0, 0, 5000, 9000]))


def edge_config(rng, y):
    mixed = rng.random() < 0.45
    region = rng.choice(REGIONS[:4]) if mixed else rng.choice(["SCOTLAND", "WALES"])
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


def simulate(homes, y, names, choice=None, persons=(), periods=None, declares=True, awards=None):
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
            if h["kind"] == "student" and j == 0:
                p["childcare_grant_full_time_student"] = True
                p["childcare_grant_student_finance_eligible"] = True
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
            if k.get("sen"):
                p["childcare_grant_child_has_special_educational_needs"] = True
            people[f"c{i}_{j}"] = p
            ms.append(f"c{i}_{j}")
        b = {"members": ms}
        if choice is not None:
            b[FORGO] = {y: choice}
        if h["kind"] == "student":
            b.update(would_claim_uc={y: h["claims"]}, would_claim_uc_childcare={y: False}, WTC_childcare_element={y: 0}, would_claim_tfc={y: declares})
            if periods is not None:
                b["tax_free_childcare_eligible_declaration_periods"] = {y: periods}
        if awards is not None:
            most, award = awards[i]
            b["uc_maximum_amount"] = {y: 12 * most}
            b["uc_income_reduction"] = {y: 12 * (most - award)}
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
    if mode == "fix":
        names = LISTED + ["childcare_grant", "uc_maximum_amount", "uc_earned_income_before_work_allowance"] + MORE
        json.dump([{n: x[0] for n, x in simulate([h], y, names).items()} for z, _, h in FIXED if z == y], open(f"{path}.{'main' if tree != folder and 'main-tree' in tree else 'change'}", "w"))
        return
    if mode == "params":
        import policyengine_uk as pe

        system = pe.CountryTaxBenefitSystem()
        out = {n: {} for n in TABLES}
        for z in range(2016, 2032):
            u = system.parameters(f"{z}-04-30").gov.dwp.universal_credit
            e, w, up = u.elements, u.means_test.work_allowance, 86.67 if z == 2020 else 0
            out["SA"][z] = [float(u.standard_allowance.amount[k]) + up for k in ("SINGLE_OLD", "COUPLE_OLD")]
            out["CHILD"][z] = [float(e.child.first.higher_amount), float(e.child.amount)] if z > 2017 else list(CHILD[z])
            out["DIS"][z] = [float(e.child.disabled.amount), float(e.child.severely_disabled.amount)]
            out["WA"][z] = [float(w.with_housing), float(w.without_housing)]
            out["CAP"][z] = [float(e.childcare.cap[k]) for k in ("1", "2")]
        json.dump(out, open(f"{folder}/params.json", "w"))
        return
    if mode == "named-homes":
        json.dump([dict(h, kind="named") for z, h in NAMED if z == y], open(path + ".homes", "w"))
        return
    if mode == "high-homes":
        rng = random.Random(SEED * 40_000 + y)
        base = [high_config(rng) for _ in range(150)]
        he = simulate([with_pay(h, 9800) for h in base], y, ["uc_housing_costs_element"], False)["uc_housing_costs_element"]
        homes = [dict(with_pay(h, p), he=e, cfg=i) for i, (h, e) in enumerate(zip(base, he)) for p in pays_near_line(h, y, e, rng) + pays_where_awards_end(h, y, e)]
        json.dump([h for h in homes if 50_270 < h["adults"][0][1] < 99_950], open(path + ".homes", "w"))
        return
    if mode.startswith("st") and mode.endswith("-homes"):
        rng = random.Random(SEED * 50_000 + y)
        json.dump([student_home(rng, y) for _ in range(260)], open(path + ".homes", "w"))
        return
    if mode.startswith("st"):
        homes, kind, number = json.load(open(path + ".homes")), mode.split("-")[1], int(mode[2])
        out = simulate(homes, y, LISTED + MORE + PARTS + ["childcare_grant", "childcare_grant_household_income"], {"claim": False, "topup": True}.get(kind),
                       PERSONS, number or None, kind != "keep")
        json.dump(out, open(f"{path}.{kind}", "w"))
        return
    if mode == "near-homes":
        rng = random.Random(SEED * 10_000 + y)
        base = [config(rng, y) for _ in range(CONFIGS)]
        he = simulate([with_pay(h, 9800 if len(h["adults"]) == 1 else 9000) for h in base], y, ["uc_housing_costs_element"], False)["uc_housing_costs_element"]
        homes = [dict(with_pay(h, p), he=e, cfg=i) for i, (h, e) in enumerate(zip(base, he)) for p in pays_near_line(h, y, e, rng)]
        json.dump(homes, open(path + ".homes", "w"))
        return
    if mode == "edge-homes":
        rng = random.Random(SEED * 30_000 + y)
        base = [edge_config(rng, y) for _ in range(48)]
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
                    homes += [with_pay(h, nil - x / slope) for x in (15, 50, 100, 170, 250, 340, 450, 600, 800, 1100, 1500, 2000, 2800)]
                    break
        json.dump([h for h in homes if h["adults"][0][1] > 0], open(path + ".homes", "w"))
        return
    if mode == "rand-homes":
        rng = random.Random(SEED * 20_000 + y)
        json.dump([random_home(rng, y) for _ in range(120)], open(path + ".homes", "w"))
        return
    homes = json.load(open(path + ".homes"))
    kind = mode.split("-")[1]
    if kind[0] == "s":
        U = json.load(open(path + ".claim"))
        awards = [maxima(h, y, U, i)[int(kind[1:])] for i, h in enumerate(homes)]
        out = simulate(homes, y, LISTED + MORE + ["uc_benefit_cap_reduction"], False, awards=awards)
    elif kind == "main":
        out = simulate(homes, y, LISTED + MORE + [FORGO])
    elif kind == "change":
        out = simulate(homes, y, LISTED + MORE + [FORGO, "uc_half_year_forgone"])
    elif kind == "claim":
        out = simulate(homes, y, LISTED + MORE + PARTS, False, PERSONS)
    else:
        out = simulate(homes, y, LISTED + MORE, True)
    json.dump(out, open(f"{path}.{kind}", "w"))


def months_from_model(h, y, U, i, keep=None):
    """For any home: the model's maximum and earnings, with each month's rates.
    The first month's elements go back to last year's where the law says so."""
    he, cc = U["uc_housing_costs_element"][i], U["uc_childcare_element"][i]
    cost = sum(k["cc"] for k in h["kids"])
    n = int(U["uc_childcare_element_eligible_children"][i])
    if U["uc_maximum_amount"][i] <= 0:
        return [0] * 12
    base = (U["uc_maximum_amount"][i] - U["uc_april_rates_adjustment"][i] - cc - (520.02 if y == 2021 else 0)) / 12
    adults = h["adults"]
    lost = 0
    if old_first(y):
        couple = len(adults) > 1
        now, then = SA[y][couple], SA[y - 1][couple] - (86.67 if y == 2021 else 0)
        own = (U["uc_standard_allowance"][i] - (520.02 if y == 2021 else 0)) / 12
        lost += own * (1 - then / now)
        for x in U["person_uc_individual_child_element"][i]:
            j = min((0, 1), key=lambda j: abs(x / 12 - CHILD[y][j]))
            lost += x / 12 * (1 - CHILD[y - 1][j] / CHILD[y][j])
        for j, name in enumerate(("disabled", "severely_disabled")):
            for x in U[f"person_uc_individual_{name}_child_element"][i]:
                lost += x / 12 * (1 - DIS[y - 1][j] / DIS[y][j])
    ni = U["person_ni_class_1_employee"][i][: len(adults)]
    earned = U["uc_earned_income_before_work_allowance"][i] + sum(ni)
    split = y in (2021, 2022, 2023)
    out = []
    for m in range(12):
        most = base - (lost if m == 0 else 0) + (86.67 if y == 2021 and m < 6 else 0) + (min(0.85 * cost / 12, cc_cap(y, m, n)) if cc > 0 else 0)
        paid = sum(ni_month(y, m, p) for a, p in adults if a < 66) if split else sum(ni) / 12
        out.append(max(most - U["uc_unearned_income"][i] / 12 - taper(y, m) * max(earned / 12 - paid - allowance(y, m, he > 0), 0), 0))
        if keep is not None:
            keep.append((most, out[-1]))
    return out


def maxima(h, y, U, i):
    """Each period's maximum and award, from the same sums as months_from_model."""
    out = []
    months_from_model(h, y, U, i, out)
    return out or [(0, 0)] * 12


STATES = (0, 1, 6, 7)  # 2021-22: periods 0; 1 to 5; 6; 7 to 11 each have one award


def quarter_top_ups(h, y, total):
    """``total`` shared among the quarters by the days on which each child's scheme is open."""
    year = [0.0] * 4
    starts = [datetime.date(y, 4, 6), datetime.date(y, 7, 6), datetime.date(y, 10, 6), datetime.date(y + 1, 1, 6), datetime.date(y + 1, 4, 6)]
    for k, d in zip(h["kids"], kids_disabled(h)):
        open_days = share(y, k["age"], d) * (starts[4] - starts[0]).days
        cost = min(0.2 * k["cc"], 4000 if d else 2000)
        for q in range(4):
            before, length = (starts[q] - starts[0]).days, (starts[q + 1] - starts[q]).days
            year[q] += cost / 4 * min(max(open_days - before, 0), length) / length
    return [x * total / sum(year) for x in year] if sum(year) > 0 and total > 0 else [0] * 4


def scottish_2021(h, on):
    """Ten pounds a week for each child under 6, for the weeks of seven days from the
    first day of each run of awards that have a day in it."""
    if h["region"] != "SCOTLAND":
        return 0
    starts = [datetime.date(2021 + (m + 3) // 12, (m + 3) % 12 + 1, 6) for m in range(13)]
    weeks, m = 0, 0
    while m < 12:
        n = m
        while n < 12 and on[n]:
            n += 1
        weeks += -(-(starts[n] - starts[m]).days // 7)
        m = max(n, m + 1)
    return 10 * min(weeks, 52) * sum(k["age"] < 6 for k in h["kids"])


def by_quarters(h, y, months, up, awarded, nothing, follow_on):
    """The best of the sixteen sets of quarters with a claim. ``awarded[m]`` and
    ``nothing`` hold a year's amounts by name with that month's award and with none;
    ``follow_on(on)`` gives the payments that hang on dates."""
    best = None
    for claimed in itertools.product((True, False) if sum(up) > 0.01 or DECLINES else (True,), repeat=4):
        on = [claimed[m // 3] and months[m] >= 0.01 for m in range(12)]
        v = {n: sum((awarded[m] if on[m] else nothing)[n] for m in range(12)) / 12 for n in nothing}
        v["universal_credit"] = sum(months[m] - awarded[m]["cap"] / 12 for m in range(12) if on[m])
        v["tax_free_childcare"] = sum(up[q] for q in range(4) if not any(on[3 * q: 3 * q + 3]))
        v.update(follow_on(on))
        v["total"] = sum(x for n, x in v.items() if n != "cap")
        if best is None or v["total"] > best["total"] + 0.005:
            best = dict(v, claimed="".join("C" if c else "T" for c in claimed))
    return best


def judge(folder, y, near, winter=True, name=None):
    path = f"{folder}/{name or ('near' if near else 'rand')}-{y}"
    homes = json.load(open(path + ".homes"))
    M, C, U, F = [json.load(open(f"{path}.{k}")) for k in ("main", "change", "claim", "topup")]
    states = [json.load(open(f"{path}.s{k}")) for k in STATES] if y == 2021 else []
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
        else:
            months = months_from_model(h, y, U, i)
        cap = U["uc_benefit_cap_reduction"][i]
        award = max(sum(months) - cap, 0)
        tl = top_up(h, y) if near else f["tax_free_childcare"]
        own_tl = top_up(h, y) if (f["tax_free_childcare"] > 0 and y > 2017) else f["tax_free_childcare"]
        if not near and y > 2017:
            tl = own_tl
        lc = dict(u, universal_credit=award)
        if not (monthly or near):
            lc["scottish_child_payment"] = u["scottish_child_payment"] * sum(x >= 0.01 for x in months) / 12
        if monthly or near:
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
        ch = lambda v: "H" if min(v["universal_credit"], v["tax_free_childcare"]) > 0.005 else "C" if v["universal_credit"] > 0.005 else "T" if v["tax_free_childcare"] > 0.005 else "N"
        half = C["uc_half_year_forgone"][i]
        nothing = {n: f[n] for n in LISTED}
        nothing.update(tax_free_childcare=0, universal_credit=0, best_start_grant=0, cap=0)
        grant0 = F["best_start_grant"][i]
        nothing["other"] = rest(f) - grant0
        ups = quarter_top_ups(h, y, tl)
        if y == 2021:
            year = []
            for S in states:
                a = {n: S[n][i] for n in LISTED}
                other = S["household_net_income"][i] - sum(a.values()) + a["warm_home_discount"] - S["best_start_grant"][i]
                a.update(tax_free_childcare=0, universal_credit=0, best_start_grant=0, cap=S["uc_benefit_cap_reduction"][i], other=other)
                year.append(a)
            which = [0] + [1] * 5 + [2] + [3] * 5
            grants = [S["best_start_grant"][i] for S in states]

            def follow_on(on):
                return dict(best_start_grant=max([grants[which[m]] for m in range(12) if on[m]] + [grant0]),
                            scottish_child_payment=max(scottish_2021(h, on), f["scottish_child_payment"]),
                            northern_ireland_energy_payment=max(200 * on[8] * (h["region"] == "NORTHERN_IRELAND"), f["northern_ireland_energy_payment"]))
            q = by_quarters(h, y, months, ups, [year[k] for k in which], nothing, follow_on)
            pick = {n: q[n] for n in LISTED}
            L = dict(listed=tot(pick), wide=q["total"] - r0)
            Q = L["wide"]
        else:
            a = {n: u[n] for n in LISTED}
            a.update(tax_free_childcare=0, universal_credit=0, best_start_grant=0, cap=cap, other=rest(u) - U["best_start_grant"][i])

            def follow_on(on):
                part = sum(on) / 12
                d = dict(best_start_grant=U["best_start_grant"][i] if any(on) else grant0)
                if near or monthly:
                    d.update({n: max(x, f[n]) for n, x in follow(h, y, [x * o for x, o in zip(months, on)], winter).items() if n != "council_tax_reduction"})
                else:
                    d.update({n: f[n] + (u[n] - f[n]) * (part if n == "scottish_child_payment" else any(on)) for n in LISTED[2:6] + ["warm_home_discount"]})
                return d
            q = by_quarters(h, y, months, ups, [a] * 12, nothing, follow_on)
            Q = q["total"] - r0
        rows.append(dict(half=half, Q=Q, claimed=q["claimed"], whole=U["uc_counts_the_whole_year"][i], i=i, y=y, h=h, m=m, c=c, u=u, f=f, L=L, T=T, lead=Lc - Lf, award=award, months=months, tl=tl, own_tl=own_tl,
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
            f"L {s(r['pick'])}={r['L']['listed']:.0f} wide {r['T']['m']['wide']:.0f},{r['T']['c']['wide']:.0f},{r['L']['wide']:.0f} lead {r['lead']:.0f} q {r['claimed']} half {r['half']:.0f} net {r['c']['household_net_income'] - r['m']['household_net_income']:.0f} U {r['u']['universal_credit']:.0f} mo {min(r['months']):.0f}-{max(r['months']):.0f}")


def summary(rows, name, show, say):
    if not rows:
        return
    moved = [r for r in rows if any(abs(r["m"][n] - r["c"][n]) > 0.01 for n in LISTED + ["household_net_income"])]
    say(f"## {name}: homes {len(rows)}, move {len(moved)}, law lead within 100/300/1000: " + "/".join(str(sum(abs(r["lead"]) <= x for r in rows)) for x in (100, 300, 1000))
        + f"; law C/T/N/half {[sum(r['law'] == x for r in rows) for x in 'CTNH']}; main {[sum(r['cm'] == x for r in rows) for x in 'CTNH']}; change {[sum(r['cc'] == x for r in rows) for x in 'CTNH']}")
    for key in ("listed", "wide"):
        def further(r):
            return abs(r["T"]["c"][key] - r["L"][key]) - abs(r["T"]["m"][key] - r["L"][key])
        worse = sorted([r for r in rows if further(r) > 0.05], key=further, reverse=True)
        near = [r for r in rows if further(r) < -0.05]
        say(f"  {key}: further >5p {len(worse)}, >1 {sum(further(r) > 1 for r in worse)}, >10 {sum(further(r) > 10 for r in worse)}, max {further(worse[0]) if worse else 0:.2f}; nearer {len(near)}; "
            f"mean abs gap main {sum(abs(r['T']['m'][key] - r['L'][key]) for r in rows) / len(rows):.1f} change {sum(abs(r['T']['c'][key] - r['L'][key]) for r in rows) / len(rows):.1f}")
        if worse:
            say(f"   by kind {dict(Counter(r['h']['kind'] for r in worse))} by year {dict(Counter(r['y'] for r in worse))}; Council Tax Reduction lower than main in {sum(r['c'][LISTED[6]] < r['m'][LISTED[6]] - 0.01 for r in worse)}; second child without costs in {sum(any(k['cc'] == 0 for k in r['h']['kids']) for r in worse)}; main/change/law choice {dict(Counter(r['cm'] + r['cc'] + r['law'] for r in worse))}; region {dict(Counter(r['h']['region'][:6] for r in worse))}; no award by law in first period only {sum(r['months'][0] < 0.01 < min(r['months'][1:]) for r in worse)}, some later {sum(min(r['months'][1:]) < 0.01 for r in worse)}, none {sum(min(r['months']) >= 0.01 for r in worse)}")
        for r in (worse if key == "wide" else [])[:show]:
            say(f"   +{further(r):.2f} " + describe(r))
    g = lambda r, L: abs(r["T"]["c"]["wide"] - L) - abs(r["T"]["m"]["wide"] - L)
    if rows[0]["y"] != 2021 or len({r["y"] for r in rows}) > 1:
        w = [r for r in rows if g(r, r["Q"]) > 1]
        say(f"  side check, law may split the year by quarter: further {len(w)} (most {max([g(r, r['Q']) for r in w], default=0):.0f}), of them not further with a whole-year choice {sum(g(r, r['L']['wide']) <= 1 for r in w)}" + ("; " + describe(max(w, key=lambda r: g(r, r["Q"]))) if w else ""))
    else:
        say(f"  2021-22: law's quarters {dict(Counter(r['claimed'] if r['pick']['universal_credit'] > 0.005 else 'none' for r in rows).most_common(8))}; change's half forgone {dict(Counter(int(r['half']) for r in rows))}; tested on the whole year {sum(r['whole'] > 0 for r in rows)}, of them further {sum(r['whole'] > 0 and g(r, r['L']['wide']) > 1 for r in rows)}; mean the change falls short of law {sum(r['L']['wide'] - r['T']['c']['wide'] for r in rows) / len(rows):.1f}, over law by >1 in {sum(r['T']['c']['wide'] - r['L']['wide'] > 1 for r in rows)}")
    if rows[0]["y"] == rows[-1]["y"] == 2021:
        x = max(rows, key=lambda r: r["T"]["c"]["wide"] - r["L"]["wide"])
        say(f"   most above the law {x['T']['c']['wide'] - x['L']['wide']:.1f} " + describe(x))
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
    for r in sorted(turn, key=lambda r: -abs(r["lead"]))[:1]:
        say("   turned " + describe(r))


def student_law(h, y, K, F, i, runs_on, number):
    """What the law gives: keep the grant and any claim (A), or declare for every
    child it can (B). ``K`` is the run without a declaration, ``F`` with the top-up."""
    ks, dis = h["kids"], kids_disabled(h)
    ok = [k["age"] < (17 if k.get("sen") else 15) for k in ks]
    n = sum(ok)
    income = K["childcare_grant_household_income"][i]
    limit = {0: 0, 1: 20_107.23}.get(n, 28_914.47)
    grant = min(0.85 * sum(k["cc"] for k, o in zip(ks, ok) if o), 52 * (199.62 if n == 1 else 342.24)) if n and (income < limit or K["childcare_grant"][i] > 0) else 0
    months = months_from_model(h, y, K, i)
    award = sum(months) if K["universal_credit"][i] > 0 else 0
    a = K["household_net_income"][i] + K["warm_home_discount"][i] - K["childcare_grant"][i] - K["universal_credit"][i] + grant + award
    works = all(p >= 16 * 52 * NMW[y] for _, p in h["adults"])
    up = [min(0.2 * k["cc"], 4000 if d else 2000) * share(y, k["age"], d) * works for k, d in zip(ks, dis)]
    opened = [share(y, k["age"], d) for k, d, x in zip(ks, dis, up) if x > 0]
    taken = max((1 if x >= 1 else min(x + runs_on / 12, 1) for x in opened), default=0)
    b = F["household_net_income"][i] + F["warm_home_discount"][i] - F["tax_free_childcare"][i] - F["childcare_grant"][i] - F["universal_credit"][i] + sum(up) + grant * (1 - taken)
    ordinary = sum(min(0.2 * k["cc"], 2000) * share(y, k["age"], False) for k in ks) * works > 0
    return a, (b if sum(up) > 0 else None), ordinary, grant, sum(up), award


def students(folder, say):
    for y in (2025, 2026):
        for number in (0, 1, 2, 3, 4):
            path = f"{folder}/st{number}-{y}"
            homes = json.load(open(path + ".homes"))
            M, C, K, F = [json.load(open(f"{path}.{k}")) for k in ("main", "change", "keep", "topup")]
            names = ["household_net_income", "universal_credit", "tax_free_childcare", "childcare_grant", "council_tax_reduction", "warm_home_discount"]
            moved = [i for i in range(len(homes)) if any(abs(M[n][i] - C[n][i]) > 0.01 for n in names)]
            text = f"% {y} periods {number or 'left out'}: homes {len(homes)} (claim {sum(h['claims'] for h in homes)}), move {len(moved)}, grant kept main {sum(x > 0 for x in M['childcare_grant'])} change {sum(x > 0 for x in C['childcare_grant'])}, below main {sum(C['household_net_income'][i] < M['household_net_income'][i] - 0.01 for i in moved)} (most {min([C['household_net_income'][i] - M['household_net_income'][i] for i in moved], default=0):.0f})"
            shown = []
            for reading in ("best", "declares"):
                for runs_on in (0, 3, 5):
                    bad = []
                    for i, h in enumerate(homes):
                        a, b, ordinary, grant, up, award = student_law(h, y, K, F, i, runs_on, number)
                        if number == 4 and b is not None and not h["claims"]:
                            law = b
                        elif reading == "best" or b is None:
                            law = max(a, b if b is not None else a)
                        else:
                            law = b if ordinary and not h["claims"] else max(a, b) if number == 4 or h["claims"] else a
                        t = [S["household_net_income"][i] + S["warm_home_discount"][i] for S in (M, C)]
                        x = abs(t[1] - law) - abs(t[0] - law)
                        if x > 1:
                            bad.append((x, i, law, a, b, grant, up))
                    text += f"; {reading} +{runs_on} months: further {len(bad)}" + (f" most {max(bad)[0]:.0f}" if bad else "")
                    if runs_on in (0, 3):
                        shown += [(reading, runs_on, *x) for x in sorted(bad, reverse=True)[:2]]
            say(text)
            for reading, runs_on, x, i, law, a, b, grant, up in shown[:4]:
                h = homes[i]
                kids = " ".join(f"{k['age']}{k['dis'][0]}{'m' if k.get('mob') else ''}{'p' if k.get('pip') else ''}{'s' if k.get('sen') else ''}/{k['cc']}" for k in h["kids"])
                v = lambda S: "/".join(f"{S[n][i]:.0f}" for n in names[1:])
                say(f"%  {reading} +{runs_on} +{x:.0f} {h['region'][:6]} {h['adults']} [{kids}] claims {h['claims']} r{h['rent']} M {v(M)} C {v(C)} keep {v(K)} law {law:.0f} (A {a:.0f} B {b if b is None else round(b)} grant {grant:.0f} up {up:.0f}) M net {M['household_net_income'][i]:.0f} C net {C['household_net_income'][i]:.0f}")


def test_recount():
    lines = []
    say = lambda s: lines.append(str(s)[:392])
    here = os.getcwd()
    folder = tempfile.mkdtemp()
    tree = f"{folder}/main-tree"
    subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "origin", MAIN], check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", tree, MAIN], check=True)
    near_years, extra_years, edge_years, rand_years, sets = [], [], [], [], []
    if PART == "A1":
        near_years = [2021]
        sets = [("near", 2021), ("edge", 2021), ("rand", 2021)] + [("named", y) for y in (2019, 2021, 2022, 2023, 2025)]
    elif PART == "A2":
        near_years, extra_years = [2022, 2023], [2024, 2025]
        sets = [("near", y) for y in near_years + extra_years] + [("high", 2022)]
    elif PART == "B1":
        edge_years, rand_years = list(range(2018, 2031)), list(range(2017, 2031))
        sets = [("edge", y) for y in edge_years] + [("rand", y) for y in rand_years]
    else:
        sets = [(f"st{n}", y) for n in range(5) for y in (2025, 2026)]
    first = [("params", 2025, here)] + [(f"{k}-homes", y, here) for k, y in sets]
    second = [(f"{k}-{x}", y, tree if x == "main" else here) for k, y in sets for x in ("main", "change", "keep" if k[:2] == "st" else "claim", "topup")]
    if PART == "A1":
        second += [("fix", y, t) for y in (2021, 2026) for t in (here, tree)]
    third = [(f"{k}-s{n}", y, tree) for k, y in sets if y == 2021 for n in STATES]

    def run_all(jobs, at_once=4):
        jobs, live, bad = list(jobs), [], []
        while jobs or live:
            while jobs and len(live) < at_once:
                mode, y, t = jobs.pop(0)
                log = open(f"{folder}/{mode}-{y}{'-main' if t == tree else ''}.log", "w")
                live.append((subprocess.Popen([sys.executable, os.path.abspath(__file__), mode, str(y), folder, t], cwd=t, env=dict(os.environ, PYTHONPATH=t), stdout=log, stderr=log), f"{mode}-{y}{'-main' if t == tree else ''}"))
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

    bad = run_all(first) or run_all(second) or run_all(third)
    if bad:
        raise AssertionError("\n" + "\n".join(lines[:30]))
    global FIRST, DISCOUNT, DECLINES
    g = lambda r: abs(r["T"]["c"]["wide"] - r["L"]["wide"]) - abs(r["T"]["m"]["wide"] - r["L"]["wide"])
    model = json.load(open(f"{folder}/params.json"))
    off = []
    for name, t in TABLES.items():
        for z in range(2016, 2032):
            if z in t:
                off += [f"{name} {z} mine {x} model {v:.2f}" for x, v in zip(t[z], model[name][str(z)]) if abs(x - v) > 0.005]
            else:
                t[z] = tuple(model[name][str(z)])
    say(f"# yearly amounts that differ from the model's to 2026-27: {off}")

    def rates_check(rows, name):
        """My award with one rate all year beside the model's, then what the first period changes."""
        global FIRST
        FIRST = False
        near = "he" in rows[0]["h"]
        gaps, change = [], []
        for r in rows:
            y = r["y"]
            one = award_april(r["h"], y, r["h"]["he"]) if near else r["even"]
            gaps.append(r["pre"] - (one if y != 2021 else 0))
        FIRST = True
        for r in rows:
            change.append(sum(r["months"]) - r["plain"])
        gaps = [x - sum(r["months"]) if r["y"] == 2021 else x for x, r in zip(gaps, rows)]
        gaps = [x for x, r in zip(gaps, rows) if not r["whole"]] or [0]
        say(f"# {name}: model award - my sum at one rate most {max(gaps, key=abs):.2f}, over 6: {sum(abs(x) > 6 for x in gaps)}; first period's old rates move the award by {min(change):.2f} to {max(change):.2f}; top-up - mine over 1: {sum(abs(r['f']['tax_free_childcare'] - r['own_tl']) > 1 for r in rows)}")

    def without_first(y, near, name=None, **k):
        """The same homes if the first period already has the new rates (periods that begin on or after the Monday)."""
        global FIRST
        FIRST = False
        w = [r for r in judge(folder, y, near, name=name, **k) if g(r) > 1]
        FIRST = True
        say(f"@ {name or 'near'} {y} with new rates in the first period: further {len(w)}" + (f" most {g(max(w, key=g)):.0f} " + describe(max(w, key=g)) if w else ""))

    def add_plain(rows, folder, name):
        global FIRST
        FIRST = False
        U = {}
        for r in rows:
            y = r["y"]
            U.setdefault(y, json.load(open(f"{folder}/{name}-{y}.claim")))
            r["plain"] = sum(award_months(r["h"], y, r["h"]["he"])) if "he" in r["h"] else sum(months_from_model(r["h"], y, U[y], r["i"]))
            r["even"] = r["plain"] if y not in (2021, 2022, 2023) else r["pre"]
        FIRST = True
        return rows

    if PART == "A1":
        for y in (2021, 2026):
            a, b = [json.load(open(f"{folder}/fix-{y}.{k}")) for k in ("main", "change")]
            for (z, name, h), m, c in zip([x for x in FIXED if x[0] == y], a, b):
                say(f"F {y} {name}: " + "; ".join(f"{n} {m[n]:.2f} > {c[n]:.2f}" if abs(m[n] - c[n]) > 0.004 else f"{n} {m[n]:.2f}" for n in m if m[n] or c[n]))
        for y in (2025, 2019, 2021, 2022, 2023):
            for r in judge(folder, y, False, name="named"):
                say(f"! further {max(g(r), 0):.0f} main {r['cm']} change {r['cc']} law {r['law']}: " + describe(r))
        for y in near_years:
            rows = add_plain(judge(folder, y, True), folder, "near")
            rates_check(rows, f"near {y}")
            summary(rows, f"near {y}", 3, say)
        for name in ("edge", "rand"):
            for DECLINES in (False, True):
                rows = add_plain(judge(folder, 2021, False, name=name), folder, name)
                w = [r for r in rows if g(r) > 1]
                say(f"~ {name} 2021, a family with no top-up {'may decline the claim' if DECLINES else 'keeps its claim'}: further {len(w)}, of them with a top-up to take {sum(r['tl'] > 0.01 for r in w)}, disabled child {sum(any(kids_disabled(r['h'])) for r in w)}, main {dict(Counter(r['cm'] for r in w))}")
                if not DECLINES:
                    summary(rows, f"{name} 2021", 3, say)
        w = [r for r in judge(folder, 2021, True) if g(r) > 1]
        say(f"~ near 2021, a family with no top-up may decline the claim: further {len(w)}" + (" " + describe(max(w, key=g)) if w else ""))
    elif PART == "A2":
        for y in near_years:
            rows = add_plain(judge(folder, y, True), folder, "near")
            rates_check(rows, f"near {y}")
            summary(rows, f"near {y}", 3, say)
            without_first(y, True)
        summary(judge(folder, 2023, True, winter=False), "near 2023 without the 301", 2, say)
        rows = add_plain(judge(folder, 2022, True, name="high"), folder, "high")
        rates_check(rows, "high")
        summary(rows, "Scotland 2022 above 50,270", 3, say)
        without_first(2022, True, name="high")
        for y in extra_years:
            rows = add_plain(judge(folder, y, True), folder, "near")
            rates_check(rows, f"near {y}")
            summary(rows, f"near {y}", 3, say)
            without_first(y, True)
    elif PART == "B1":
        rows = [r for y in rand_years for r in add_plain(judge(folder, y, False), folder, "rand")]
        rates_check(rows, "random")
        summary(rows, "random 2017-2030", 4, say)
        w = [r for y in (2023,) for r in judge(folder, y, False, winter=False) if g(r) > 1]
        say(f"@ random 2023 without the 301: further {len(w)}")
        rows = [r for y in edge_years for r in add_plain(judge(folder, y, False, name="edge"), folder, "edge")]
        rates_check(rows, "edge")
        summary(rows, "edge 2018-2030", 5, say)
        summary([r for r in rows if r["y"] == 2021], "edge 2021 alone", 5, say)
        say(f"$ edge by kind and region {dict(Counter(r['h']['kind'] + ' ' + r['h']['region'][:6] for r in rows))}")
        w = [r for r in judge(folder, 2023, False, winter=False, name="edge") if g(r) > 1]
        say(f"@ edge 2023 without the 301: further {len(w)}" + (" " + describe(max(w, key=g)) if w else ""))
        for y in edge_years:
            w = [r for r in rows if r["y"] == y and g(r) > 1]
            say(f"$ edge {y}: homes {sum(r['y'] == y for r in rows)}, further {len(w)}" + (f", most {g(max(w, key=g)):.0f} " + describe(max(w, key=g)) if w else ""))
    else:
        students(folder, say)
    raise AssertionError("\n" + "\n".join(lines))


if __name__ == "__main__":
    worker(*sys.argv[1:])
