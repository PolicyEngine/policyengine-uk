"""Throwaway reader table: not for merging."""
import datetime as dt
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

D = dt.date
DAY = dt.timedelta(1)
C = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
RATE = {2015: 2.8, 2016: 2.8, 2017: 2.85, 2018: 2.95, 2019: 3, 2020: 3.05, 2021: 3.05, 2022: 3.15, 2023: 3.45, 2024: 0, 2025: 0}
SPT = {2015: 5965, 2016: 5965, 2017: 6025, 2018: 6205, 2019: 6365, 2020: 6475, 2021: 6515, 2022: 11908.01, 2023: 12570.01, 2024: 6725, 2025: 6845, 2026: 7105}
FLAT = "gov.hmrc.national_insurance.class_2.flat_rate"


def addm(b, months):
    t = b.year * 12 + b.month - 1 + months
    y, m = divmod(t, 12)
    last = (D(y + (m == 11), (m + 1) % 12 + 1, 1) - DAY).day
    return D(y, m + 1, min(b.day, last))


def spa(b, male):
    """Pensions Act 1995 Schedule 4 paragraph 1."""
    if male and b < D(1953, 12, 6):
        return addm(b, 780)
    k = (b.year - 1950) * 12 + b.month - 4 - (b.day < 6)
    if b < D(1953, 4, 6):
        return addm(D(2010, 5, 6), 2 * k)
    if b < D(1953, 12, 6):
        return addm(D(2016, 7, 6), 4 * (k - 36))
    if b < D(1954, 10, 6):
        return addm(D(2019, 3, 6), 2 * (k - 44))
    if b < D(1960, 4, 6):
        return addm(b, 792)
    if b < D(1961, 3, 6):
        return addm(b, 792 + k - 119)
    return addm(b, 804)


def weeks(y, b, male):
    s = D(y, 4, 6)
    while s.weekday() != 6:
        s += DAY
    n = 0
    a, p = addm(b, 192), spa(b, male)
    while s <= D(y + 1, 4, 5):
        n += (s + 6 * DAY >= a) and (s <= p)
        s += 7 * DAY
    return n


def age_on(b, d):
    return d.year - b.year - ((d.month, d.day) < (b.month, b.day))


def draw(y):
    r = random.Random(100 + y)
    pool = []
    for male in (True, False):
        b = D(y - 68, 1, 1)
        while b < D(y - 59, 1, 1):
            if D(y, 4, 1) <= spa(b, male) <= D(y + 1, 4, 12):
                pool.append((b, male))
            b += DAY
    out = []
    for i in range(46):
        if i < 12:
            b, male = D(y - 16, 4, 1) + r.randrange(0, 378) * DAY, r.random() < 0.5
        elif i < 38:
            b, male = r.choice(pool)
        else:
            b, male = D(y - r.choice([12, 30, 45, 58, 72, 85]), 5, 9) + r.randrange(0, 200) * DAY, r.random() < 0.5
        if (b.month, b.day) == (2, 29):
            b -= DAY
        t = SPT[y]
        pr = r.choice([0, -500, t, t - 1, 3000, 9000, 9000, 14000, 14000, 30000, 30000, 70000])
        out.append((b, male, pr, r.choice([0, 0, 0, 4000, 60000]), r.choice([0, 0, 40])))
    return out


def sit(y, ppl, mode="dob"):
    s = {"people": {}, "benunits": {}, "households": {}}
    i = h = 0
    while i < len(ppl):
        k = h % 4
        n = 1 if k in (2, 3) else 2
        m = [f"p{j}" for j in range(i, min(i + n, len(ppl)))]
        for j, q in enumerate(m, i):
            b, male, pr, pay, care = ppl[j]
            e = {"age": {y: age_on(b, D(y, 10, 6))}, "is_male": {y: male}, "self_employment_income": {y: pr}, "employment_income": {y: pay}, "care_hours": {y: care}}
            if mode == "dob":
                e["date_of_birth"] = {y: int(b.strftime("%Y%m%d"))}
            else:
                e["months_since_last_birthday"] = {y: random.Random(j).random() * 11.99}
            s["people"][q] = e
        if k == 1:
            for q in m:
                s["benunits"][f"b{h}{q}"] = {"members": [q]}
        else:
            s["benunits"][f"b{h}"] = {"members": m}
        s["households"][f"h{h}"] = {"members": m, "country": {y: C[(h // 2 + h) % 4]}, "rent": {y: 6000}, "tenure_type": {y: "RENT_PRIVATELY"}, "council_tax": {y: 1500}}
        i += len(m)
        h += 1
    return s


def get(sim, v, y):
    return np.asarray(sim.calculate(v, y), dtype=float)


VARS = ["ni_class_2", "ni_class_4", "household_net_income", "universal_credit", "pension_credit", "council_tax_reduction", "housing_benefit", "carers_allowance", "esa_exempt_work_earnings", "uc_minimum_income_floor_national_insurance"]


def test_table():
    L, bad, stats = [], [], {}

    def put(name, y, x):
        t = " ".join("." if abs(v) < 0.005 else str(int(round(v * 100))) for v in x)
        while t:
            L.append(f"T|{name}|{y}|{t[:370]}|")
            t = t[370:]

    def check(tag, y, ppl, sim, rate):
        c2 = get(sim, "ni_class_2", y)
        pr = get(sim, "ni_class_4_profits", y)
        o = np.array([rate * weeks(y, b, m) * (q >= SPT.get(y, 6725)) for (b, m, *_), q in zip(ppl, pr)])
        w = np.abs(c2 - o) > 0.02
        stats[tag] = (int(w.sum()), int((o > 0).sum()))
        bad.extend(f"{tag} {ppl[i][0]} male{int(ppl[i][1])} profit{pr[i]:.0f} spa{spa(*ppl[i][:2])} got{c2[i]:.2f} law{o[i]:.2f}" for i in np.where(w)[0][:1])

    for y in RATE:
        ppl = draw(y)
        sim = Simulation(situation=sit(y, ppl))
        for v in VARS:
            if v in sim.tax_benefit_system.variables and (v in VARS[:3] or y in (2016, 2018, 2019, 2021, 2023)):
                put(v[:22], y, get(sim, v, y))
        check(str(y), y, ppl, sim, RATE[y])
    for y in (2025, 2026):
        ppl = draw(y)
        sim = Simulation(situation=sit(y, ppl), reform={FLAT: {str(y): 3.5}})
        check(f"reform{y}", y, ppl, sim, 3.5)
        put("reform", y, get(sim, "ni_class_2", y))
    for y in (2016, 2019, 2021):
        ppl = draw(y)
        sim = Simulation(situation=sit(y, ppl, "months"))
        dob = get(sim, "date_of_birth", y).astype(int)
        q = [(D(v // 10000, v // 100 % 100, v % 100), *p[1:]) for v, p in zip(dob, ppl)]
        check(f"months{y}", y, q, sim, RATE[y])
        put("months", y, get(sim, "ni_class_2", y))
    pytest.fail("TABLE (people differing from the hand rule, people who owe) by year: " + str(stats) + "\n" + "\n".join(bad[:16]) + "\n" + "\n".join(L), pytrace=False)
