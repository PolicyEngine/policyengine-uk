"""Made-up pensioner households with the amounts the law gives, drawn from a seed."""

import random

B = {2002: 75.5, 2003: 77.45, 2004: 79.6, 2005: 82.05, 2006: 84.25, 2007: 87.3}
B |= {2008: 90.7, 2009: 95.25, 2010: 97.65, 2011: 102.15, 2012: 107.45}
B |= {2013: 110.15, 2014: 113.1, 2015: 115.95, 2016: 119.3, 2017: 122.3}
B |= {2018: 125.95, 2019: 129.2, 2020: 134.25, 2021: 137.6, 2022: 141.85}
B |= {2023: 156.2, 2024: 169.5, 2025: 176.45, 2026: 184.9}
N = {2016: 155.65, 2017: 159.55, 2018: 164.35, 2019: 168.6, 2020: 175.2}
N |= {2021: 179.6, 2022: 185.15, 2023: 203.85, 2024: 221.2, 2025: 230.25, 2026: 241.3}
# The rise each April, from the previous September's prices.
CPI = {2011: 3.1, 2012: 5.2, 2013: 2.2, 2014: 2.7, 2015: 1.2, 2016: 0, 2017: 1.0}
CPI |= {2018: 3.0, 2019: 2.4, 2020: 1.7, 2021: 0.5, 2022: 3.1, 2023: 10.1}
CPI |= {2024: 6.7, 2025: 1.7, 2026: 3.8}
NATIONS = ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND")


def prices(a, b):
    f = 1.0
    for y in range(a + 1, b + 1):
        f *= 1 + CPI.get(y, 0) / 100
    return f


def age_on(born, year):
    return year - born // 10000 - (born % 10000 > 1006)


def first_year(r, calc):
    """Somebody who reaches pension age between October and April of the report year."""
    male = r.random() < 0.5
    when = r.choice([calc - 1, calc - 1, calc - 2])
    m, d = r.choice([(10, 20), (11, 9), (12, 15), (1, 5), (2, 20), (3, 9)])
    first = when + (m < 4)
    if when <= 2015:
        male, born = True, (first - 65) * 10000 + m * 100 + d
    elif when >= 2021:
        born = (first - 66) * 10000 + m * 100 + d
    else:
        raise ValueError(when)
    return male, born, when


def biography(r, calc, mode=None):
    """A person's true story: sex, birth, parts of the pension, when reported."""
    male = r.random() < 0.5
    line = 1951 if male else 1953
    while mode == "first":
        male, born, when = first_year(r, calc)
        line = 1951 if male else 1953
        basic = born < line * 10000 + 406
        age = age_on(born, when)
        break
    while mode != "first":
        when = r.choice([calc, calc - 1, calc - 1, calc - 2, calc - 3, r.randint(2002, calc)])
        if when < 2002 or when > calc:
            continue
        if r.random() < 0.2:
            born = line * 10000 + r.choice([405, 406, 407, 404, 101, 1231])
        else:
            born = r.randint(1918, 1959) * 10000 + r.randint(1, 12) * 100 + r.randint(1, 28)
        basic = born < line * 10000 + 406
        age = age_on(born, when)
        if age < (65 if basic else 66) or (not basic and when < 2016):
            continue
        break
    share = r.choice([1, 1, 1, 0.5, 0, round(r.random(), 4)])
    addon = r.choice([0, 0, 0.01, 25, 50, round(r.uniform(1, 150), 2)]) if when >= 2010 else 0
    extra = r.choice([0, 0, 0, 10, round(r.uniform(1, 60), 2)]) if when >= 2010 else 0
    if not share and not addon:
        share = 1
    table = B if basic else N
    old = 0.25 * (basic and age >= 80)
    report = (share * table[when] + addon + extra + old) * 52
    now = 0.25 * (basic and age_on(born, calc) >= 80)
    law = share * table[calc] + (addon + extra) * prices(when, calc) + now
    return dict(male=male, born=born, when=when, basic=basic, share=share, addon=addon,
                extra=extra, report=report, law=law * 52, calc=calc)


def entries(r, b, fixed=False):
    """What somebody types in for that person."""
    when, calc, born = b["when"], b["calc"], b["born"]
    if fixed:
        ages = r.choice([[when], [when - 1], [(when + calc) // 2], [calc - 1]])
    else:
        ages = r.choice([[calc], [when, calc], list(range(when, calc + 1)), [when - 1, calc], [calc - 1, calc]])
    p = {
        "age": {y: age_on(born, y) for y in sorted(set(ages))},
        "gender": {y: "MALE" if b["male"] else "FEMALE" for y in (when, calc)},
        "state_pension_reported": {when: b["report"]},
    }
    dates = r.choice([[], [], [when], [calc], [when, calc], [calc - 1]])
    # A date needs the age of its own year in the year calculated.
    dates = [d for d in dates if d != calc or calc in ages]
    if dates:
        p["date_of_birth"] = {d: born for d in dates}
    if b["extra"]:
        p["state_pension_increase_in_payment"] = {when: b["extra"] * 52}
    if (b["share"] < 1 and b["addon"]) or r.random() < 0.3:
        p["state_pension_flat_share"] = {when: b["share"]}
        p["state_pension_addon_weekly_base"] = {when: b["addon"]}
        p["state_pension_split_type"] = {when: "BASIC" if b["basic"] else "NEW"}
    return p


def homes(seed, count, calc, fixed=False, mode=None):
    r = random.Random(seed)
    out = []
    for _ in range(count):
        n = r.choice([1, 1, 1, 2, 2])
        couple = [biography(r, calc, mode) for _ in range(n)]
        out.append(dict(people=[entries(r, b, fixed) for b in couple], truth=couple,
                        nation=r.choice(NATIONS)))
    return out
