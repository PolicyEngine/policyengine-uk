"""Throwaway reader table: not for merging."""
import base64
import datetime as dt
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

D = dt.date
DAY = dt.timedelta(1)
# Pensions Act 1995 Schedule 4 paragraph 1, tables 1 and 2, as printed.
TABLE = [[D(int(x[:4]), int(x[4:6]), int(x[6:])) for x in row.split("-")] for row in """19500406-19500505-20100506 19500506-19500605-20100706 19500606-19500705-20100906 19500706-19500805-20101106 19500806-19500905-20110106 19500906-19501005-20110306 19501006-19501105-20110506 19501106-19501205-20110706 19501206-19510105-20110906 19510106-19510205-20111106 19510206-19510305-20120106 19510306-19510405-20120306 19510406-19510505-20120506 19510506-19510605-20120706 19510606-19510705-20120906 19510706-19510805-20121106 19510806-19510905-20130106 19510906-19511005-20130306 19511006-19511105-20130506 19511106-19511205-20130706 19511206-19520105-20130906 19520106-19520205-20131106 19520206-19520305-20140106 19520306-19520405-20140306 19520406-19520505-20140506 19520506-19520605-20140706 19520606-19520705-20140906 19520706-19520805-20141106 19520806-19520905-20150106 19520906-19521005-20150306 19521006-19521105-20150506 19521106-19521205-20150706 19521206-19530105-20150906 19530106-19530205-20151106 19530206-19530305-20160106 19530306-19530405-20160306 19530406-19530505-20160706 19530506-19530605-20161106 19530606-19530705-20170306 19530706-19530805-20170706 19530806-19530905-20171106 19530906-19531005-20180306 19531006-19531105-20180706 19531106-19531205-20181106 19531206-19540105-20190306 19540106-19540205-20190506 19540206-19540305-20190706 19540306-19540405-20190906 19540406-19540505-20191106 19540506-19540605-20200106 19540606-19540705-20200306 19540706-19540805-20200506 19540806-19540905-20200706 19540906-19541005-20200906""".split()]
RATE = {2015: 2.8, 2016: 2.8, 2017: 2.85, 2018: 2.95, 2019: 3, 2020: 3.05, 2021: 3.05, 2022: 3.15, 2023: 3.45, 2024: 0, 2025: 0}
SPT = {2015: 5965, 2016: 5965, 2017: 6025, 2018: 6205, 2019: 6365, 2020: 6475, 2021: 6515, 2022: 11908.005, 2023: 12570.005}
LIMITS = {2015: (8060, 42385), 2016: (8060, 43000), 2017: (8164, 45000), 2018: (8424, 46350), 2019: (8632, 50000), 2020: (9500, 50000), 2021: (9568, 50270), 2022: (11908, 50270), 2023: (12570, 50270)}
FLAT = "gov.hmrc.national_insurance.class_2.flat_rate"
COUNTRY = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
REGION = ["NORTH_WEST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def plus(b, years):
    try:
        return b.replace(year=b.year + years)
    except ValueError:
        return D(b.year + years, 3, 1)


def pension_day(b, male):
    if male and b < D(1953, 12, 6):
        return plus(b, 65)
    if b < D(1950, 4, 6):
        return plus(b, 60)
    for start, end, day in TABLE:
        if start <= b <= end:
            return day
    if b < D(1960, 4, 6):
        return plus(b, 66)
    return D(2100, 1, 1)


def weeks(year, b, male):
    sunday = next(D(year, 4, 6) + i * DAY for i in range(7) if (D(year, 4, 6) + i * DAY).weekday() == 6)
    n, old, sixteen = 0, pension_day(b, male), plus(b, 16)
    while sunday < D(year + 1, 4, 6):
        n += sixteen <= sunday + 6 * DAY and old >= sunday
        sunday += 7 * DAY
    return n


def age(b, day):
    return day.year - b.year - ((day.month, day.day) < (b.month, b.day))


def calc(sim, v, y):
    return np.asarray(sim.calculate(v, y), dtype=float)


def reg100(y, profit, class1, class2):
    """Regulation 100 as written, with 9.73 and 2.73 per cent in 2022-23."""
    low, high = LIMITS[y]
    m, a = (0.0973, 0.0273) if y == 2022 else (0.09, 0.02)
    main = m * max(min(profit, high) - low, 0)
    full = main + a * max(profit - high, 0)
    if class1 <= 0 and class2 <= 0:
        return full
    four = m * (high - low) + 53 * RATE[y] - class1 - class2
    if four > 0 and four > class1 + class2 + main + 1e-6:
        return min(full, four)
    four = max(four, 0)
    eight = a * max(min(high, profit) - low - four / m, 0)
    return min(full, four + eight + a * max(profit - high, 0))


@pytest.mark.parametrize("year", list(range(2015, 2024)) + [2025])
def test_every_birthday(year):
    """Everyone who turns 16 or reaches pension age from March to May of the
    next year, one for each day of birth and each sex."""
    r = random.Random(year)
    people = []
    day = D(1949, 1, 1)
    while day < D(1960, 4, 6):
        for male in (True, False):
            if D(year, 3, 20) <= pension_day(day, male) <= D(year + 1, 4, 20):
                people.append((day, male))
        day += DAY
    day = D(year - 16, 3, 20)
    while day <= D(year - 15, 4, 20):
        people.append((day, r.random() < 0.5))
        day += DAY
    s = {"people": {}, "benunits": {}, "households": {}}
    pays = []
    for i, (b, male) in enumerate(people):
        pay = r.choice([0, 0, 9000, 30000, 60000, 90000])
        profit = r.choice([13000, 30000, 50000, 55000, 60000, 90000, 200000])
        pays.append((pay, profit))
        s["people"][f"p{i}"] = {"age": {year: age(b, D(year, 10, 6))}, "date_of_birth": {year: int(b.strftime("%Y%m%d"))}, "is_male": {year: male}, "self_employment_income": {year: profit}, "employment_income": {year: pay}}
        s["benunits"][f"b{i}"] = {"members": [f"p{i}"]}
        s["households"][f"h{i}"] = {"members": [f"p{i}"], "country": {year: COUNTRY[i % 4]}}
    rate = RATE[year] or 3.5
    sim = Simulation(situation=s, reform=None if RATE[year] else {FLAT: {str(year): rate}})
    two = calc(sim, "ni_class_2", year)
    want = np.array([weeks(year, b, m) * rate for b, m in people])
    bad = [i for i in range(len(people)) if abs(two[i] - want[i]) > 0.01]
    line = f"{year}: {len(people)} birthdays, Class 2 wrong {len(bad)} {[(str(people[i][0]), people[i][1], round(two[i], 2), round(want[i], 2)) for i in bad[:3]]}"
    if RATE[year]:
        four, one = calc(sim, "ni_class_4", year), calc(sim, "ni_class_1_employee", year)
        primary, liable = calc(sim, "ni_class_1_employee_primary", year), calc(sim, "ni_class_4_liable", year)
        law = [reg100(year, pays[i][1], primary[i] * (one[i] > 0), want[i]) * liable[i] for i in range(len(people))]
        off = [i for i in range(len(people)) if abs(four[i] - law[i]) > 0.03]
        line += f"; Class 4 off reg 100 {len(off)} {[(str(people[i][0]), people[i][1], pays[i], round(four[i], 2), round(law[i], 2)) for i in off[:2]]}"
    pytest.fail("LINE " + line[:370])


def test_homes():
    names = ["ni_class_2", "ni_class_4", "esa_exempt_work_earnings", "carers_allowance", "pension_credit_self_employment_deductions", "uc_minimum_income_floor_national_insurance"]
    lines, blob = [], b""
    for y in list(range(2015, 2027)):
        r = random.Random(31 * y)
        s = {"people": {}, "benunits": {}, "households": {}}
        kind = []

        def person(name, what):
            male = r.random() < 0.5
            p = {"is_male": {y: male}}
            if what == "old":
                while True:
                    b = D(1950, 1, 1) + r.randrange(3700) * DAY
                    if D(y, 4, 1) <= pension_day(b, male) <= D(y + 1, 4, 10):
                        break
                    if y > 2025 or r.random() < 0.001:
                        b = D(y - 70, 1, 1)
                        break
            elif what == "young":
                b = D(y - 16, 4, 1) + r.randrange(370) * DAY
            else:
                b = None
            if b:
                p.update(age={y: age(b, D(y, 10, 6))}, date_of_birth={y: int(b.strftime("%Y%m%d"))})
            else:
                p["age"] = {y: r.choice([15, 16, 30, 45, 60, 65, 66, 67, 75])}
            p["self_employment_income"] = {y: r.choice([-2000, 0, 3000, SPT.get(y, 6845), int(SPT.get(y, 6845)) - 1, 9000, 12570, 12571, 20000, 50270, 70000])}
            p["employment_income"] = {y: r.choice([0, 0, 0, 5000, 12000, 60000])}
            p["state_pension_reported"] = {y: r.choice([0, 0, 7000])}
            kind.append(what if (pension_day(b, male) if b else 0) or what != "old" else what)
            s["people"][name] = p
            return name

        for i in range(70):
            what = ["old", "old", "young", "other", "age only"][i % 5]
            home = []
            for u in range(1 + (i % 7 == 0)):
                m = [person(f"p{i}{u}a", what if u == 0 else "other")]
                if r.random() < 0.4:
                    m.append(person(f"p{i}{u}b", "other"))
                s["benunits"][f"b{i}{u}"] = {"members": m, "would_claim_uc": {y: True}, "would_claim_pc": {y: True}}
                home += m
            s["households"][f"h{i}"] = {"members": home, "region": {y: REGION[i % 4]}, "rent": {y: r.choice([0, 7000])}, "council_tax": {y: 1500}}
        sim = Simulation(situation=s)
        for v in names:
            blob += np.round(calc(sim, v, y) * 100).astype("<i4").tobytes()
        net = calc(sim, "household_net_income", y)
        blob += np.round(net * 100).astype("<i4").tobytes()
        lines.append(f"{y} people {len(kind)} {''.join(k[0] for k in kind)}")
    t = base64.b64encode(zlib.compress(blob, 9)).decode()
    lines += ["B64 " + t[i : i + 370] for i in range(0, len(t), 370)]
    pytest.fail("TABLE\n" + "\n".join(lines))
