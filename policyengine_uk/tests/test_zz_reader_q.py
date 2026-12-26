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


@pytest.mark.parametrize("y", range(2015, 2027))
def test_limit(y):
    rows = carers(y)
    out = {}
    def put(name, homes, reform=None):
        sim = sim_of(homes, y, reform)
        out[name] = dict(e=nums(sim, "carers_allowance_earnings", y, 4), ca=nums(sim, "carers_allowance", y, 2),
            csp=nums(sim, "carer_support_payment", y, 2), ni=nums(sim, "ni_class_1_employee", y, 4), net=nums(sim, "household_net_income", y, 2))
    put("plain", [one(r, y, is_full_year_category_a_director=r["kind"] == "director") for r in rows])
    put("entered", [one(r, y, ni_class_1_employee=r["ni"]) for r in rows])
    put("declared", [one(r, y, is_full_year_category_a_director=r["kind"] in ("director", "undeclared")) for r in rows])
    if y in (2021, 2022, 2023, 2026):
        put("reform", [one(r, y, is_full_year_category_a_director=r["kind"] == "director") for r in rows],
            {"gov.hmrc.national_insurance.class_1.employee_scale[1].rate": {str(y): 0.15}})
    emit(f"limit{y}", out)


CORE = ["carers_allowance_earnings", "carers_allowance", "carer_support_payment", "ni_class_1_employee", "national_insurance", "income_tax",
    "universal_credit", "household_net_income", "household_benefits", "household_tax"]


def wide_homes(y, n=20):
    r = random.Random(990000 + y); homes = []
    for h in range(n):
        def adult(old=False):
            p = dict(age=r.randint(66, 85) if old else r.randint(18, 64))
            c = r.random()
            if c < .65: p["employment_income"] = round(r.choice([r.uniform(4000, 16000), r.uniform(9000, 24000), r.uniform(20000, 90000)]), 2)
            if .55 < c < .8: p["self_employment_income"] = round(r.uniform(-9000, 30000), 2)
            if r.random() < .55: p["care_hours"] = r.choice([35, 40, 60])
            if r.random() < .35: p["employee_pension_contributions"] = round(p.get("employment_income", 0) * r.random() * .8, 2)
            if r.random() < .2: p["personal_pension_contributions"] = round(r.uniform(0, 9000), 2)
            if r.random() < .15: p["carers_allowance_care_charges"] = round(r.uniform(0, 5000), 2)
            if r.random() < .15: p["statutory_sick_pay"] = round(r.uniform(0, 3000), 2)
            if r.random() < .15: p["is_full_year_category_a_director"] = True
            if r.random() < .1: p["savings_interest_income"] = round(r.uniform(0, 3000), 2)
            if old: p["state_pension"] = round(r.uniform(0, 9000), 2)
            return p
        old = r.random() < .15
        fam = [adult(old)] + ([adult(old)] if r.random() < .5 else []) + [dict(age=r.randint(0, 15)) for _ in range(r.choice([0, 0, 1, 2]))]
        fs = [fam] + ([[adult(r.random() < .3)]] if r.random() < .3 else [])
        homes.append((NATIONS[h % 4], fs, {"rent": round(r.uniform(0, 12000), 2) if r.random() < .5 else 0}))
    return homes


@pytest.mark.parametrize("y0", range(2015, 2031, 2))
def test_wide(y0):
    out = {}
    for y in (y0, y0 + 1):
        homes = wide_homes(y)
        sim = sim_of(homes, y)
        core = {n: nums(sim, n, y, 3) for n in CORE}
        crc = {}
        for n, v in sorted(sim.tax_benefit_system.variables.items()):
            if str(v.definition_period) not in ("year", "DateUnit.YEAR"):
                continue
            try:
                a = sim.calculate(n, y)
                a = np.asarray(a)
                a = np.round(a.astype(float), 3) + 0.0 if a.dtype.kind in "fiub" else a.astype(str)
                crc[n] = zlib.crc32(a.tobytes())
            except Exception as e:
                crc[n] = type(e).__name__
        out[y] = dict(core=core, crc=crc)
    emit(f"wide{y0}", out)
