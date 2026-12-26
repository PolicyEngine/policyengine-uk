"""Drawn carers and the law's National Insurance for each kind of pay. Exact fractions."""
import random
from datetime import date, timedelta
from fractions import Fraction as F

LIMIT = {2015:110,2016:110,2017:116,2018:120,2019:123,2020:128,2021:132,2022:132,2023:139,2024:151,2025:196,2026:204}
WPT = {2015:155,2016:155,2017:157,2018:162,2019:166,2020:183,2021:184,2022:242,2023:242,2024:242,2025:242,2026:242}
WUEL = {2015:815,2016:827,2017:866,2018:892,2019:962,2020:962,2021:967,2022:967,2023:967,2024:967,2025:967,2026:967}
MPT = {2015:672,2016:672,2017:680,2018:702,2019:719,2020:792,2021:797,2022:1048,2023:1048,2024:1048,2025:1048,2026:1048}
MUEL = {2015:3532,2016:3583,2017:3750,2018:3863,2019:4167,2020:4167,2021:4189,2022:4189,2023:4189,2024:4189,2025:4189,2026:4189}
APT = {2015:8060,2016:8060,2017:8164,2018:8424,2019:8632,2020:9500,2021:9568,2022:11908,2023:12570,2024:12570,2025:12570,2026:12570}
AUEL = {2015:42385,2016:43000,2017:45000,2018:46350,2019:50000,2020:50000,2021:50270,2022:50270,2023:50270,2024:50270,2025:50270,2026:50270}
PA = {2015:10600,2016:11000,2017:11500,2018:11850,2019:12500,2020:12500,2021:12570,2022:12570,2023:12570,2024:12570,2025:12570,2026:12570}

def rates(d):
    if date(2022,4,6) <= d < date(2022,11,6): return F(1325,10000), F(325,10000)
    if d < date(2024,1,6): return F(12,100), F(2,100)
    if d < date(2024,4,6): return F(10,100), F(2,100)
    return F(8,100), F(2,100)

def penny(x):
    p = x * 100
    n = p.numerator // p.denominator
    return F(n + (1 if p - n > F(1,2) else 0), 100)

def ni_on(pay, d, y, weekly):
    pt = (WPT if weekly else MPT)[y]; uel = (WUEL if weekly else MUEL)[y]
    if y == 2022 and d < date(2022,7,6): pt = 190 if weekly else 823
    m, a = rates(d)
    return penny(m * max(F(0), min(pay, F(uel)) - pt) + a * max(F(0), pay - uel))

def month_ends(y):
    out = []
    for i in range(12):
        m = 4 + i; yy = y + (m - 1) // 12; mm = (m - 1) % 12 + 1
        n = date(yy + (mm == 12), mm % 12 + 1, 1)
        out.append(n - timedelta(1))
    return out

def fridays(y):
    d = date(y,4,6)
    while d.weekday() != 4: d += timedelta(1)
    return [d + timedelta(7*i) for i in range(52)]

def director(pay, y):
    m, a = (F(1273,10000), F(273,10000)) if y == 2022 else (F(115,1000), F(2,100)) if y == 2023 else (rates(date(y,5,1)))
    return penny(m * max(F(0), min(pay, F(AUEL[y])) - APT[y]) + a * max(F(0), pay - AUEL[y]))

def law_ni(kind, pay, y, par):
    pay = F(pay)
    if kind == "month": return sum(ni_on(pay/12, d, y, False) for d in month_ends(y))
    if kind == "week": return sum(ni_on(pay/52, d, y, True) for d in fridays(y))
    if kind in ("director", "undeclared"): return director(pay, y)
    if kind == "twojobs":
        s = F(par).limit_denominator(1000)
        return sum(ni_on(pay*s/12, d, y, False) + ni_on(pay*(1-s)/12, d, y, False) for d in month_ends(y))
    w = {"alternate": [F(1)-F(par).limit_denominator(1000), F(1)+F(par).limit_denominator(1000)]*6,
         "fall": [F(1)+F(par).limit_denominator(1000)]*6 + [F(1)-F(par).limit_denominator(1000)]*6,
         "started": [F(0)]*6 + [F(2)]*6}[kind]
    return sum(ni_on(pay/12*k, d, y, False) for k, d in zip(w, month_ends(y)))

KINDS = ["month","month","month","week","week","director","director","undeclared","twojobs","alternate","fall","started"]
NATIONS = ["ENGLAND","WALES","SCOTLAND","NORTHERN_IRELAND"]

def carers(y, n=480):
    r = random.Random(77000 + y); rows = []
    for i in range(n):
        kind = KINDS[i % 12]; nation = NATIONS[(i // 12) % 4] if r.random() < .6 else "ENGLAND"
        lim = LIMIT[y] * 52
        pay = round(r.uniform(lim * .97, lim * 2.1), 2) if r.random() < .93 else round(r.uniform(lim * 2, 60000), 2)
        if r.random() < .15: pay = float(round(pay / 520) * 520)
        par = {"twojobs": round(r.uniform(.05,.5),3)}.get(kind, round(r.uniform(.03,.6),3))
        ni = law_ni(kind, str(pay), y, str(par))
        c = r.random()
        gap = r.uniform(-.05,.05) if c < .35 else r.uniform(-.6,.6) if c < .6 else r.uniform(-6,6) if c < .85 else r.uniform(-60,60)
        target = lim + 52 * gap
        personal = r.random() < .25
        tax = .2 * max(0, pay - PA[y]) if personal else 0
        pen = max(0, round(2 * (pay - float(ni) - tax - target), 2))
        if not personal: pen = min(pen, pay)
        rows.append(dict(kind=kind, nation=nation, pay=pay, par=par, pen=pen, personal=personal, ni=float(ni)))
    return rows


import base64, json, zlib
import numpy as np
import pytest
from policyengine_uk import Simulation



def emit(tag, data):
    raw = base64.b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("table\nQQ " + tag + " " + raw + " QQ", pytrace=False)


def sim_of(homes, y, reform=None):
    """homes: list of (nation, [family: [person dict]], household dict)"""
    s = dict(people={}, benunits={}, households={})
    keys = sorted({k for _, fs, _ in homes for f in fs for p in f for k in p})
    zero = {"is_full_year_category_a_director": False}
    for h, (nation, fs, extra) in enumerate(homes):
        allp = []
        for b, f in enumerate(fs):
            ids = []
            for j, p in enumerate(f):
                i = f"p{h}_{b}_{j}"
                s["people"][i] = {k: {str(y): p.get(k, zero.get(k, 0))} for k in keys}
                ids.append(i)
            s["benunits"][f"b{h}_{b}"] = {"members": ids}
            allp += ids
        s["households"][f"h{h}"] = {"members": allp, "country": {str(y): nation}, **{k: {str(y): v} for k, v in extra.items()}}
    return Simulation(situation=s, reform=reform)


def one(r, y, **more):
    return (r["nation"], [[dict(age=45, care_hours=40, employment_income=r["pay"],
        **{"personal_pension_contributions" if r["personal"] else "employee_pension_contributions": r["pen"]}, **more)]], {})


def nums(sim, name, y, d):
    return [round(float(v), d) for v in sim.calculate(name, y)]



V = ["carers_allowance_earnings", "carers_allowance", "carer_support_payment", "ni_class_1_employee", "universal_credit", "income_tax",
     "scottish_carer_supplement", "household_benefits", "household_net_income"]
EPC, PPC, NI, DIR = "employee_pension_contributions", "personal_pension_contributions", "ni_class_1_employee", "is_full_year_category_a_director"
P26 = {"employment_income": 13440, EPC: 5524.56}
CASES = {
  "week2015": (2015, "ENGLAND", {"employment_income": 180.06 * 52, EPC: 6973.20}),
  "week2015 entered": (2015, "ENGLAND", {"employment_income": 180.06 * 52, EPC: 6973.20, NI: 156.52}),
  "week2017": (2017, "ENGLAND", {"employment_income": 9360, EPC: 6367.92}),
  "week2017 entered": (2017, "ENGLAND", {"employment_income": 9360, EPC: 6367.92, NI: 143.52}),
  "dir2021": (2021, "ENGLAND", {"employment_income": 13440, EPC: 5524.56, DIR: True}),
  "dir2026": (2026, "ENGLAND", {**P26, DIR: True}),
  "undeclared2026": (2026, "ENGLAND", P26),
  "undeclared2026 entered": (2026, "ENGLAND", {**P26, NI: 69.60}),
  "uneven2026 entered": (2026, "ENGLAND", {**P26, NI: 140.16}),
  "dir2022 example": (2022, "ENGLAND", {"employment_income": 12258, PPC: 10697.86, DIR: True}),
  "employee2026 example": (2026, "ENGLAND", {"employment_income": 1121.94 * 12, EPC: 463.88 * 12}),
  "employee2026 scot": (2026, "SCOTLAND", {"employment_income": 1121.94 * 12, EPC: 463.88 * 12}),
  "scot undeclared": (2026, "SCOTLAND", P26),
  "scot declared": (2026, "SCOTLAND", {**P26, DIR: True}),
  "ni undeclared": (2026, "NORTHERN_IRELAND", P26),
  "ni charges": (2026, "NORTHERN_IRELAND", {"employment_income": 12000, "carers_allowance_care_charges": 2000}),
  "eng charges": (2026, "ENGLAND", {"employment_income": 12000, "carers_allowance_care_charges": 2000}),
  "contracted 2026 student": (2026, "ENGLAND", {"employment_income": 20000, EPC: 4000}),
}
# Two jobs of £6,115.30 a year in 2020-21: each pays £509.61 a month, under £792, so no NI is due.
# Two jobs of £5,543.97 in 2017-18 and £5,650.20 in 2019-20: also under the monthly threshold.
for y, pay, pen in ((2020, 12230.60, 10496.33), (2020, 12830.67, 11552.65), (2019, 11300.40, 9166.72)):
    CASES[f"jobs{y} {pay}"] = (y, "ENGLAND", {"employment_income": pay, EPC: pen})
    CASES[f"jobs{y} {pay} entered0"] = (y, "ENGLAND", {"employment_income": pay, EPC: pen, NI: 0})


def test_cases():
    out = {}
    for name, (y, nation, p) in CASES.items():
        s = {"people": {"c": {k: {str(y): v} for k, v in {"age": 45, "care_hours": 40, **p}.items()}},
             "benunits": {"b": {"members": ["c"]}}, "households": {"h": {"members": ["c"], "country": {str(y): nation}}}}
        sim = Simulation(situation=s)
        out[name] = [round(float(sim.calculate(v, y)[0]), 4) for v in V]
    # two families, NI entered for the first only
    y = "2026"; two = {k: {y: v} for k, v in {"age": 45, "care_hours": 40, **P26, DIR: True}.items()}
    sim = Simulation(situation={"people": {"a": {**two, NI: {y: 69.60}}, "z": two}, "benunits": {"b": {"members": ["a"]}, "d": {"members": ["z"]}},
        "households": {"h": {"members": ["a", "z"], "country": {y: "ENGLAND"}}}})
    for i in (0, 1):
        out[f"two families {i}"] = [round(float(sim.calculate(v, 2026)[i]), 4) for v in V[:4]]
    emit("cases", out)
