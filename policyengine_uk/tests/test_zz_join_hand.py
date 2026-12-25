"""Throwaway reader test: not for merging. Made-up people only.

Class 1, 2 and 4 worked out by hand for one person per day of birth and sex who
turns 16 or reaches State Pension age in or near the year.
"""
import collections
import datetime as dt
import random

import numpy as np
import pytest

from policyengine_uk import Simulation

D, DAY = dt.date, dt.timedelta(1)
# Pensions Act 1995 Schedule 4 paragraph 1, tables 1 and 2: first birth day of
# each group and the day its members reach pensionable age.
STEPS = """19500406-20100506 19500506-20100706 19500606-20100906 19500706-20101106 19500806-20110106 19500906-20110306 19501006-20110506 19501106-20110706 19501206-20110906 19510106-20111106 19510206-20120106 19510306-20120306 19510406-20120506 19510506-20120706 19510606-20120906 19510706-20121106 19510806-20130106 19510906-20130306 19511006-20130506 19511106-20130706 19511206-20130906 19520106-20131106 19520206-20140106 19520306-20140306 19520406-20140506 19520506-20140706 19520606-20140906 19520706-20141106 19520806-20150106 19520906-20150306 19521006-20150506 19521106-20150706 19521206-20150906 19530106-20151106 19530206-20160106 19530306-20160306 19530406-20160706 19530506-20161106 19530606-20170306 19530706-20170706 19530806-20171106 19530906-20180306 19531006-20180706 19531106-20181106 19531206-20190306 19540106-20190506 19540206-20190706 19540306-20190906 19540406-20191106 19540506-20200106 19540606-20200306 19540706-20200506 19540806-20200706 19540906-20200906""".split()
ymd = lambda s: D(int(s[:4]), int(s[4:6]), int(s[6:]))
STEPS = [tuple(ymd(x) for x in s.split("-")) for s in STEPS]
# year: weekly primary threshold, weekly upper limit, main rate (as the model
# holds them for the year), Class 2 rate, Class 2 test, Class 4 limits.
LAW = {
    2015: (155, 815, 0.12, 2.80, 5965, 8060, 42385),
    2016: (155, 827, 0.12, 2.80, 5965, 8060, 43000),
    2017: (157, 866, 0.12, 2.85, 6025, 8164, 45000),
    2018: (162, 892, 0.12, 2.95, 6205, 8424, 46350),
    2019: (166, 962, 0.12, 3.00, 6365, 8632, 50000),
    2020: (183, 962, 0.12, 3.05, 6475, 9500, 50000),
    2021: (184, 966.73, 0.12, 3.05, 6515, 9568, 50270),
    2022: (190, 966.73, 0.1325, 3.15, 11908, 11908, 50270),
    2023: (241.73, 966.73, 0.12, 3.45, 12570, 12570, 50270),
    2024: (241.73, 966.73, 0.08, 0, 12570, 12570, 50270),
    2025: (241.73, 966.73, 0.08, 0, 12570, 12570, 50270),
    2026: (241.73, 966.73, 0.08, 0, 12570, 12570, 50270),
    2027: (241.73, 966.73, 0.08, 0, 12570, 12570, 50270),
}
COUNTRY = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
NI = "gov.hmrc.national_insurance."
FLOOR = "gov.dwp.universal_credit.means_test.minimum_income_floor.self_employed_national_insurance"


def later(b, years, months=0):
    n = b.year * 12 + b.month - 1 + years * 12 + months
    y, m = divmod(n, 12)
    last = (D(y + (m == 11), (m + 1) % 12 + 1, 1) - DAY).day
    return D(y, m + 1, min(b.day, last))


def pension_day(b, male):
    if male and b < D(1953, 12, 6):
        return later(b, 65)
    if b < D(1950, 4, 6):
        return later(b, 60)
    if b < D(1954, 10, 6):
        return [day for start, day in STEPS if start <= b][-1]
    if b < D(1960, 4, 6):
        return later(b, 66)
    if b < D(1961, 3, 6):
        n = (b.year - 1960) * 12 + b.month - 4 - (b.day < 6)
        return later(b, 66, n + 1)
    if b < D(1977, 4, 6):
        return later(b, 67)
    return D(2100, 1, 1)


def age(b, day):
    return day.year - b.year - ((day.month, day.day) < (b.month, b.day))


def paydays(y):
    firsts = [D(y, m, 1) for m in range(5, 13)] + [D(y + 1, m, 1) for m in range(1, 5)]
    return [f - DAY for f in firsts]


def sundays(y):
    s = D(y, 4, 6)
    while s.weekday() != 6:
        s += DAY
    while s <= D(y + 1, 4, 5):
        yield s
        s += 7 * DAY


def birthdays(y, seed=0):
    r = random.Random(y + seed)
    out, day = [], D(1949, 1, 1)
    while day < D(1962, 1, 1):
        for male in (True, False):
            if D(y, 3, 25) <= pension_day(day, male) <= D(y + 1, 4, 15) and (day.month, day.day) != (2, 29):
                out.append((day, male))
        day += DAY
    day = D(y - 16, 3, 25)
    while day <= D(y - 15, 4, 15):
        if (day.month, day.day) != (2, 29):
            out.append((day, r.random() < 0.5))
        day += DAY
    return out


def reg100(profit, one_main, two, m, a, low, high, rate2, counts2):
    """Regulation 100(3) step by step; one_main is the main-rate Class 1 paid."""
    band = max(min(profit, high) - low, 0)
    four = m * (high - low) + (53 * rate2 - two if counts2 else 0) - one_main
    two = two if counts2 else 0
    case_1 = four > 0 and four - (one_main + two + m * band) > 1e-6
    if case_1:
        return four, abs(four - (one_main + two + m * band))
    near = abs(four - (one_main + two + m * band))
    four = max(four, 0)
    seven = max(min(high, profit) - low - four / m, 0)
    return four + a * seven + a * max(profit - high, 0), near


def world(y, people, extra, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, ((b, male), x) in enumerate(zip(people, extra)):
        s["people"][f"p{i}"] = {
            "age": {y: age(b, D(y, 10, 6))},
            "date_of_birth": {y: int(b.strftime("%Y%m%d"))},
            "is_male": {y: male},
            **{k: {y: v} for k, v in x.items()},
        }
        s["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "country": {y: COUNTRY[i % 4]}}
    return Simulation(situation=s, reform=reform)


def calc(sim, v, y):
    return np.asarray(sim.calculate(v, y), dtype=float)


def draws(y, people, status):
    r, out = random.Random(7 * y + status), []
    t2 = LAW[y][4]
    for _ in people:
        x = {
            "employment_income": r.choice([0, 0, -500, 9000, 12570, 30000, 50270, 60000, 90000, r.randrange(5000, 60000)]),
            "self_employment_income": r.choice([-2000, 0, t2 - 1, t2, t2 + 1, 13000, 30000, 50270, 55000, 90000, 200000, r.randrange(7000, 70000)]),
        }
        if status:
            x[["is_SP_age", "ni_liable"][status - 1]] = r.random() < 0.5
        if y == 2022 and r.random() < 0.15:
            x["is_full_year_category_a_director"] = True
        out.append(x)
    return out


def hand(y, b, male, x, profit, floor, rate2, counts2):
    pt, ul, main, _, t2, low, high = LAW[y]
    sixteen, old = later(b, 16), pension_day(b, male)
    mid = D(y, 10, 6)
    birth = sixteen <= mid < old
    status = birth
    if "is_SP_age" in x:
        status = sixteen <= mid and not x["is_SP_age"]
    if "ni_liable" in x:
        status = x["ni_liable"]
    days = [sixteen <= p < old for p in paydays(y)]
    weeks = [sixteen <= s + 6 * DAY and s <= old for s in sundays(y)]
    if status != birth:
        days, weeks = [status] * 12, [status] * len(weeks)
    director = x.get("is_full_year_category_a_director", False)
    if director:
        days = [status] * 12

    def class_1(pay, director=False):
        pay = max(pay, 0)
        if director:
            return status * 0.1273 * max(min(pay, 50270) - 11908, 0), status * 0.0273 * max(pay - 50270, 0)
        band = max(min(pay, ul * 52) - pt * 52, 0)
        top = max(pay - ul * 52, 0)
        add = [0.0325 if D(2022, 4, 6) <= p < D(2022, 11, 6) else 0.02 for p in paydays(y)]
        return sum(days) * main * band / 12, sum(d * q for d, q in zip(days, add)) * top / 12

    def class_2(p):
        due = p > t2 if y >= 2022 else p >= t2
        return sum(weeks) * rate2 * due

    m = {2022: 0.0973}.get(y, 0.09 if y < 2024 else 0.06)
    a = 0.0273 if y == 2022 else 0.02
    liable_4 = sixteen <= D(y, 4, 6) and old > D(y, 4, 6)

    def class_4(p):
        return m * max(min(p, high) - low, 0) + a * max(p - high, 0)

    one_main, one_top = class_1(x["employment_income"], director)
    two = class_2(profit)
    four, near = class_4(profit), 1.0
    if one_main + one_top > 0 or (counts2 and two > 0):
        cap, near = reg100(profit, one_main, two, m, a, low, high, rate2, counts2)
        four = min(four, cap)
    return {
        "months": sum(days), "weeks": sum(weeks), "near": near,
        "ni_class_1_employee": one_main + one_top,
        "ni_class_2_weeks": sum(weeks),
        "ni_class_2": two,
        "ni_class_4": four * liable_4,
        "floor_se": class_2(floor) + liable_4 * class_4(floor),
        "floor_pay": sum(class_1(floor)),
    }


CASES = [(y, s, None) for y in LAW for s in (1, 2)] + [(2021, 0, None), (2025, 2, "rate"), (2025, 1, "both"), (2026, 0, "both")]


@pytest.mark.parametrize("y,status,reform", CASES)
def test_hand(y, status, reform):
    people = birthdays(y)
    if status:
        people = people[::3]
    extra = draws(y, people, status)
    rate2, counts2 = LAW[y][3], y < 2024
    changes = {}
    if reform:
        rate2 = 3.5
        changes[NI + "class_2.flat_rate"] = {str(y): 3.5}
        if reform == "both":
            counts2 = True
            changes[NI + "class_4.annual_maximum.includes_class_2"] = {str(y): True}
    sim = world(y, people, extra, changes or None)
    other = world(y, people, extra, {**changes, FLOOR: {str(y): False}})
    profit, floor = calc(sim, "ni_class_4_profits", y), calc(sim, "uc_minimum_income_floor_gross", y)
    want = [hand(y, b, male, x, profit[i], floor[i], rate2, counts2) for i, ((b, male), x) in enumerate(zip(people, extra))]
    got = {v: calc(sim, v, y) for v in ("ni_class_1_employee", "ni_class_2_weeks", "ni_class_2", "ni_class_4")}
    name = "uc_minimum_income_floor_national_insurance"
    got["floor_se"], got["floor_pay"] = calc(sim, name, y), calc(other, name, y)
    bad = []
    for v, values in got.items():
        off = [i for i, w in enumerate(want) if abs(values[i] - w[v]) > 0.04 and not (v == "ni_class_4" and w["near"] < 0.05)]
        if off:
            bad.append(f"{v}: {len(off)} of {len(people)}: " + "; ".join(f"{people[i][0]} {'m' if people[i][1] else 'f'} {extra[i]} got {values[i]:.2f} want {want[i][v]:.2f}" for i in off[:2]))
    total = got["ni_class_1_employee"] + got["ni_class_2"] + got["ni_class_4"]
    assert np.allclose(calc(sim, "national_insurance", y), total, atol=0.05)
    assert not bad, f"LINE {y} {status} {reform} " + " | ".join(bad)


def test_coverage():
    """The draw reaches every sensible pattern of months and weeks payable."""
    seen, both = collections.Counter(), 0
    for y in LAW:
        for b, male in birthdays(y):
            w = hand(y, b, male, {"employment_income": 1}, 0, 0, 1, True)
            seen[(w["months"], w["weeks"])] += 1
    months = {m for m, _ in seen}
    weeks = {w for _, w in seen}
    assert months == set(range(13)) and weeks == set(range(54)), (months, weeks)
    assert len(seen) > 80, len(seen)
