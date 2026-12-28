import math
import random
import pytest

YEARS = [2018, 2019, 2022, 2023, 2024, 2025, 2026]
# UC Regs 2013 reg 36 (single under 25, 25+, joint under 25, 25+, first child), reg 22 lower allowance, Sch 4 para 13
UC = {
    2018: (251.77, 317.82, 395.20, 498.89, 277.08, 198, 72.16),
    2019: (251.77, 317.82, 395.20, 498.89, 277.08, 287, 73.89),
    2022: (265.31, 334.91, 416.45, 525.72, 290.00, 344, 77.87),
    2023: (292.11, 368.74, 458.51, 578.82, 315.00, 379, 85.73),
    2024: (311.68, 393.45, 489.23, 617.60, 333.33, 404, 91.47),
    2025: (316.98, 400.14, 497.55, 628.10, 339.00, 411, 93.02),
    2026: (338.58, 424.90, 528.34, 666.97, 351.88, 427, 96.55),
}
CB = {2018: 20.70, 2019: 20.70, 2022: 21.80, 2023: 24.00, 2024: 25.60, 2025: 26.05, 2026: 27.05}
# National Living Wage; reg 82(1)(a): no cap from 16 hours a week at it, whole pounds a month
NLW = {2018: 7.83, 2019: 8.21, 2022: 9.50, 2023: 10.42, 2024: 11.44, 2025: 12.21, 2026: 12.71}
PC = {2018: (163.00, 248.80), 2019: (167.25, 255.25), 2022: (182.60, 278.70), 2023: (201.05, 306.85), 2024: (218.15, 332.95), 2025: (227.10, 346.60), 2026: (238.00, 363.25)}
REGIONS = ["NORTH_EAST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
KINDS = ["wide_married", "wide_couple", "wide_relation", "wide_child", "narrow", "narrow_married", "young", "single", "grown_child", "lone_parent", "lone_parent_married", "three", "seventeen", "narrow_single_entry", "pension_married", "pension_relation", "pension_single"]
ENTRY = {"m": {"is_married": True}, "c": {"is_couple": True}, "r": {"relation_type": "COUPLE"}, "s": {"relation_type": "SINGLE"}, "": {}}


def b36(n):
    d, n, neg = "", abs(n), n < 0
    while n:
        n, k = divmod(n, 36)
        d = "0123456789abcdefghijklmnopqrstuvwxyz"[k] + d
    return ("-" if neg else "") + (d or "0")


def caps(year, region):
    if year >= 2023:
        return (16_967, 25_323) if region == "LONDON" else (14_753, 22_020)
    return (15_410, 23_000) if region == "LONDON" else (13_400, 20_000)


def homes(year):
    r = random.Random(3686 + year)
    out = []
    for i in range(102):
        kind = KINDS[i % 17]
        region = REGIONS[(i // 17) % 5] if i < 85 else r.choice(REGIONS)
        a = r.randint(48, 58)
        wide = a - r.randint(20, 23)
        e = r.choice([0, 0, 3_000, 6_000])
        f = r.choice([0, 0, 3_000, 6_000])
        ages, entry, pay = {
            "wide_married": ([a, wide], "m", [e, f]),
            "wide_couple": ([a, wide], "c", [e, f]),
            "wide_relation": ([a, wide], "r", [e, f]),
            "wide_child": ([a, wide, 10], "m", [e, f, 0]),
            "narrow": ([a, a - r.randint(0, 14)], "", [e, f]),
            "narrow_married": ([a, a - r.randint(0, 14)], "m", [e, f]),
            "young": ([24, 22], "", [e, f]),
            "single": ([a], "", [e]),
            "grown_child": ([a, wide], "", [e, 0]),
            "lone_parent": ([a, 10], "", [e, 0]),
            "lone_parent_married": ([a, 10], "m", [e, 0]),
            "three": ([60, 38, 24], "m", [e, f, 0]),
            "seventeen": ([38, 17] + [10] * (i % 2), r.choice("mr"), [e, f] + [0] * (i % 2)),
            "narrow_single_entry": ([a, a - r.randint(0, 14)], "s", [e, f]),
            "pension_married": ([90, 69], "m", [0, 0]),
            "pension_relation": ([90, 69], "r", [0, 0]),
            "pension_single": ([80], "", [0]),
        }[kind]
        savings = r.choice([0, 0, 0, 6_000, 6_001, 8_100, 16_000, 16_001])
        pension = [0] * len(ages)
        if kind.startswith("pension"):
            savings, pension[-1] = 0, r.choice([0, 1_300, 5_200])
        rent = r.choice([4_000, 7_000, 10_000, 13_000, 16_000, 20_000])
        home = dict(kind=kind, region=region, ages=ages, entry=entry, pay=pay, savings=savings, pension=pension, rent=rent)
        if not kind.startswith("pension") and r.random() < 0.35:
            # one pound below, on or above the cap that should apply
            total, cap = before_cap(year, dict(home, rent=0), True)
            if total < cap - 100:
                home["rent"] = round(cap - total + r.choice([-1, 0, 1]), 2)
        out.append(home)
    return out


def before_cap(year, h, raw=False):
    kind, ages = h["kind"], h["ages"]
    s25, s, j25, j, child, allowance, share = UC[year]
    couple = kind.startswith("wide") or kind.startswith("narrow") or kind in ("young", "three") or len(ages) == 3
    has_child = 10 in ages
    old = max(ages) >= 25
    monthly = (j if old else j25) if couple else (s if old else s25)
    monthly += child * has_child
    # a non-dependant of 21 or over
    if (kind == "grown_child" and ages[1] >= 21) or kind == "three":
        monthly -= share
    pay = sum(h["pay"]) / 12
    monthly -= (0.63 if year < 2022 else 0.55) * max(0, pay - allowance * has_child)
    monthly -= 4.35 * max(0, math.ceil((h["savings"] - 6_000) / 250))
    total = monthly * 12 + h["rent"]
    single, family = caps(year, h["region"])
    cap = family if couple or has_child else single
    return total + 52 * CB[year] * has_child, cap


def hand(year, h):
    if h["kind"].startswith("pension"):
        couple = h["kind"] != "pension_single"
        return max(0, 52 * PC[year][couple] - sum(h["pension"]))
    if h["savings"] > 16_000:
        return 0
    total, cap = before_cap(year, h)
    if sum(h["pay"]) / 12 >= math.floor(16 * NLW[year] * 52 / 12):
        cap = math.inf
    return max(0, min(total, cap) - 52 * CB[year] * (10 in h["ages"]))


def simulate(year, some):
    from policyengine_uk import Simulation

    people, units, houses = {}, {}, {}
    for i, h in enumerate(some):
        names = [f"p{i}_{k}" for k in range(len(h["ages"]))]
        for n, age, pay, pension in zip(names, h["ages"], h["pay"], h["pension"]):
            people[n] = {"age": {year: age}, "employment_income": {year: pay}, "state_pension": {year: pension}}
            if age == 17:
                people[n]["current_education"] = {year: "NOT_IN_EDUCATION"}
        units[f"b{i}"] = {"members": names, **{k: {year: v} for k, v in ENTRY[h["entry"]].items()}}
        houses[f"h{i}"] = {"members": names, "region": {year: h["region"]}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: h["rent"]}, "savings": {year: h["savings"]}, "council_tax": {year: 1_500}}
    return Simulation(situation={"people": people, "benunits": units, "households": houses})


@pytest.mark.parametrize("year", YEARS)
def test_sweep(year):
    some = homes(year)
    sim = simulate(year, some)
    lines = [f"SWEEP {year}"]
    uc = sim.calculate("universal_credit", year)
    pc = sim.calculate("pension_credit", year)
    main = [float(p if h["kind"].startswith("pension") else u) for h, u, p in zip(some, uc, pc)]
    rows = {"U": main}
    for tag, name in (("H", "housing_benefit"), ("C", "council_tax_reduction"), ("N", "household_net_income")):
        rows[tag] = [float(x) for x in sim.calculate(name, year)]
    for tag, values in rows.items():
        for k in range(0, len(values), 51):
            lines.append(f"{tag}{year}/{k}:" + ",".join(b36(round(100 * v)) for v in values[k : k + 51]))
    pytest.fail("\n".join(lines), pytrace=False)
