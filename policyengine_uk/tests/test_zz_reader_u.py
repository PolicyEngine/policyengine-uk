import json, os, subprocess, sys, tempfile, random
from datetime import date, timedelta
MAIN = "3099b82e2318560c8c168aa53ed5e04f21f2e03b"
PREV = "dfd976ba32f2f3e30ca8e65e3a2c52257b0d61d9"
T = json.loads('''{"2015": {"gfirst": [[130, 140, 120, 130], [140, 150, 135, 145], [150, 165, 170, 180], [165, 175, 285, 295], [175, 185, 340, 350], [185, 200, 480, 490], [200, 225, 630, 640], [225, 255, 860, 870], [255, null, 1090, 1100]], "glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 100, 110], [130, 140, 120, 130], [140, 150, 135, 145], [150, 165, 170, 180], [165, 175, 195, 205], [175, 185, 215, 225], [185, 200, 255, 265], [200, 225, 280, 290], [225, 255, 480, 490], [255, null, 495, 505]], "general": [230, 145], "k": [280, 290], "flat": []}, "2016": {"gfirst": [[130, 140, 120, 130], [140, 150, 135, 145], [150, 165, 175, 185], [165, 175, 290, 300], [175, 185, 345, 355], [185, 200, 490, 500], [200, 225, 640, 650], [225, 255, 875, 885], [255, null, 1110, 1120]], "glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 100, 110], [130, 140, 120, 130], [140, 150, 135, 145], [150, 165, 175, 185], [165, 175, 200, 210], [175, 185, 220, 230], [185, 200, 260, 270], [200, 225, 285, 295], [225, 255, 490, 500], [255, null, 505, 515]], "general": [235, 145], "k": [285, 295], "flat": []}, "2017": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 105, 115], [130, 140, 125, 135], [140, 150, 140, 150], [150, 165, 180, 190], [165, 175, 210, 220], [175, 185, 230, 240], [185, 200, 270, 280], [200, 225, 295, 305], [225, 255, 510, 520], [255, null, 525, 535]], "mfirst": [[0, 50, null, 10], [50, 75, 15, 25], [75, 90, 90, 100], [90, 100, 110, 120], [100, 110, 130, 140], [110, 130, 150, 160], [130, 150, 190, 200], [150, 170, 490, 500], [170, 190, 790, 800], [190, 225, 1190, 1200], [225, 255, 1690, 1700], [255, null, 1990, 2000]], "general": [245, 150], "k": [295, 305], "flat": [130, 140, 440, 450, 310]}, "2018": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 110, 120], [130, 140, 130, 140], [140, 150, 145, 155], [150, 165, 185, 195], [165, 175, 220, 230], [175, 185, 240, 250], [185, 200, 280, 290], [200, 225, 305, 315], [225, 255, 530, 540], [255, null, 545, 555]], "mfirst": [[0, 50, null, 10], [50, 75, 15, 25], [75, 90, 95, 105], [90, 100, 115, 125], [100, 110, 135, 145], [110, 130, 155, 165], [130, 150, 195, 205], [150, 170, 505, 515], [170, 190, 820, 830], [190, 225, 1230, 1240], [225, 255, 1750, 1760], [255, null, 2060, 2070]], "mdiesel": [[0, 50, 25], [50, 75, 105], [75, 90, 125], [90, 100, 145], [100, 110, 165], [110, 130, 205], [130, 150, 515], [150, 170, 830], [170, 190, 1240], [190, 225, 1760], [225, 255, 2070], [255, null, 2070]], "general": [255, 155], "k": [305, 315], "flat": [130, 140, 440, 450, 310]}, "2019": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 115, 125], [130, 140, 135, 145], [140, 150, 150, 160], [150, 165, 190, 200], [165, 175, 225, 235], [175, 185, 250, 260], [185, 200, 290, 300], [200, 225, 315, 325], [225, 255, 545, 555], [255, null, 560, 570]], "mfirst": [[0, 50, 0, 10], [50, 75, 15, 25], [75, 90, 100, 110], [90, 100, 120, 130], [100, 110, 140, 150], [110, 130, 160, 170], [130, 150, 200, 210], [150, 170, 520, 530], [170, 190, 845, 855], [190, 225, 1270, 1280], [225, 255, 1805, 1815], [255, null, 2125, 2135]], "mdiesel": [[0, 50, 25], [50, 75, 110], [75, 90, 130], [90, 100, 150], [100, 110, 170], [110, 130, 210], [130, 150, 530], [150, 170, 855], [170, 190, 1280], [190, 225, 1815], [225, 255, 2135], [255, null, 2135]], "general": [265, 160], "k": [315, 325], "flat": [135, 145, 440, 450, 320]}, "2020": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 115, 125], [130, 140, 140, 150], [140, 150, 155, 165], [150, 165, 195, 205], [165, 175, 230, 240], [175, 185, 255, 265], [185, 200, 295, 305], [200, 225, 320, 330], [225, 255, 555, 565], [255, null, 570, 580]], "mfirst": [[0, 50, 0, 10], [50, 75, 15, 25], [75, 90, 100, 110], [90, 100, 125, 135], [100, 110, 145, 155], [110, 130, 165, 175], [130, 150, 205, 215], [150, 170, 530, 540], [170, 190, 860, 870], [190, 225, 1295, 1305], [225, 255, 1840, 1850], [255, null, 2165, 2175]], "mdiesel": [[0, 50, 25], [50, 75, 110], [75, 90, 135], [90, 100, 155], [100, 110, 175], [110, 130, 215], [130, 150, 540], [150, 170, 870], [170, 190, 1305], [190, 225, 1850], [225, 255, 2175], [255, null, 2175]], "general": [270, 165], "k": [320, 330], "flat": [140, 150, 465, 475]}, "2021": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 120, 130], [130, 140, 145, 155], [140, 150, 160, 170], [150, 165, 200, 210], [165, 175, 240, 250], [175, 185, 265, 275], [185, 200, 305, 315], [200, 225, 330, 340], [225, 255, 575, 585], [255, null, 590, 600]], "mfirst": [[0, 50, 0, 10], [50, 75, 15, 25], [75, 90, 105, 115], [90, 100, 130, 140], [100, 110, 150, 160], [110, 130, 170, 180], [130, 150, 210, 220], [150, 170, 545, 555], [170, 190, 885, 895], [190, 225, 1335, 1345], [225, 255, 1900, 1910], [255, null, 2235, 2245]], "mdiesel": [[0, 50, 25], [50, 75, 115], [75, 90, 140], [90, 100, 160], [100, 110, 180], [110, 130, 220], [130, 150, 555], [150, 170, 895], [170, 190, 1345], [190, 225, 1910], [225, 255, 2245], [255, null, 2245]], "general": [280, 170], "k": [330, 340], "flat": [145, 155, 480, 490]}, "2022": {"glater": [[100, 110, 10, 20], [110, 120, 20, 30], [120, 130, 125, 135], [130, 140, 155, 165], [140, 150, 170, 180], [150, 165, 210, 220], [165, 175, 255, 265], [175, 185, 280, 290], [185, 200, 320, 330], [200, 225, 350, 360], [225, 255, 605, 615], [255, null, 620, 630]], "mfirst": [[0, 50, 0, 10], [50, 75, 15, 25], [75, 90, 110, 120], [90, 100, 140, 150], [100, 110, 160, 170], [110, 130, 180, 190], [130, 150, 220, 230], [150, 170, 575, 585], [170, 190, 935, 945], [190, 225, 1410, 1420], [225, 255, 2005, 2015], [255, null, 2355, 2365]], "mdiesel": [[0, 50, 25], [50, 75, 120], [75, 90, 150], [90, 100, 170], [100, 110, 190], [110, 130, 230], [130, 150, 585], [150, 170, 945], [170, 190, 1420], [190, 225, 2015], [225, 255, 2365], [255, null, 2365]], "general": [295, 180], "k": [350, 360], "flat": [155, 165, 510, 520]}, "2023": {"glater": [[100, 110, 10, 20], [110, 120, 25, 35], [120, 130, 140, 150], [130, 140, 170, 180], [140, 150, 190, 200], [150, 165, 230, 240], [165, 175, 280, 290], [175, 185, 310, 320], [185, 200, 355, 365], [200, 225, 385, 395], [225, 255, 665, 675], [255, null, 685, 695]], "mfirst": [[0, 50, 0, 10], [50, 75, 20, 30], [75, 90, 120, 130], [90, 100, 155, 165], [100, 110, 175, 185], [110, 130, 200, 210], [130, 150, 245, 255], [150, 170, 635, 645], [170, 190, 1030, 1040], [190, 225, 1555, 1565], [225, 255, 2210, 2220], [255, null, 2595, 2605]], "mdiesel": [[0, 50, 30], [50, 75, 130], [75, 90, 165], [90, 100, 185], [100, 110, 210], [110, 130, 255], [130, 150, 645], [150, 170, 1040], [170, 190, 1565], [190, 225, 2220], [225, 255, 2605], [255, null, 2605]], "general": [325, 200], "k": [385, 395], "flat": [170, 180, 560, 570]}, "2024": {"glater": [[100, 110, 10, 20], [110, 120, 25, 35], [120, 130, 150, 160], [130, 140, 180, 190], [140, 150, 200, 210], [150, 165, 245, 255], [165, 175, 295, 305], [175, 185, 325, 335], [185, 200, 375, 385], [200, 225, 405, 415], [225, 255, 700, 710], [255, null, 725, 735]], "mfirst": [[0, 50, 0, 10], [50, 75, 20, 30], [75, 90, 125, 135], [90, 100, 165, 175], [100, 110, 185, 195], [110, 130, 210, 220], [130, 150, 260, 270], [150, 170, 670, 680], [170, 190, 1085, 1095], [190, 225, 1640, 1650], [225, 255, 2330, 2340], [255, null, 2735, 2745]], "mdiesel": [[0, 50, 30], [50, 75, 135], [75, 90, 175], [90, 100, 195], [100, 110, 220], [110, 130, 270], [130, 150, 680], [150, 170, 1095], [170, 190, 1650], [190, 225, 2340], [225, 255, 2745], [255, null, 2745]], "general": [345, 210], "k": [405, 415], "flat": [180, 190, 590, 600]}, "2025": {"glater": [[0, 100, 20], [100, 110, 20], [110, 120, 35], [120, 130, 165], [130, 140, 195], [140, 150, 215], [150, 165, 265], [165, 175, 315], [175, 185, 345], [185, 200, 395], [200, 225, 430], [225, 255, 735], [255, null, 760]], "mfirst": [[0, 0, 10], [0, 50, 110], [50, 75, 130], [75, 90, 270], [90, 100, 350], [100, 110, 390], [110, 130, 440], [130, 150, 540], [150, 170, 1360], [170, 190, 2190], [190, 225, 3300], [225, 255, 4680], [255, null, 5490]], "mdiesel": [[0, 50, 130], [50, 75, 270], [75, 90, 350], [90, 100, 390], [100, 110, 440], [110, 130, 540], [130, 150, 1360], [150, 170, 2190], [170, 190, 3300], [190, 225, 4680], [225, 255, 5490], [255, null, 5490]], "general": [360, 220], "k": [430], "flat": [195, 620]}, "2026": {"glater": [[0, 100, 20], [100, 110, 20], [110, 120, 35], [120, 130, 170], [130, 140, 200], [140, 150, 225], [150, 165, 275], [165, 175, 325], [175, 185, 360], [185, 200, 410], [200, 225, 445], [225, 255, 760], [255, null, 790]], "mfirst": [[0, 0, 10], [0, 50, 115], [50, 75, 135], [75, 90, 280], [90, 100, 365], [100, 110, 405], [110, 130, 455], [130, 150, 560], [150, 170, 1410], [170, 190, 2270], [190, 225, 3420], [225, 255, 4850], [255, null, 5690]], "mdiesel": [[0, 50, 135], [50, 75, 280], [75, 90, 365], [90, 100, 405], [100, 110, 455], [110, 130, 560], [130, 150, 1410], [150, 170, 2270], [170, 190, 3420], [190, 225, 4850], [225, 255, 5690], [255, null, 5690]], "general": [375, 230], "k": [445], "flat": [200, 640]}}''')
OUT = ["vehicle_excise_duty", "household_tax", "household_net_income", "household_benefits", "income_tax", "universal_credit", "pension_credit", "gov_tax", "gov_balance"]
INPUTS = ["car_first_registration_date", "car_co2_emissions", "car_fuel_type", "car_list_price", "car_engine_size", "car_is_ved_exempt", "car_is_qualifying_taxi", "car_has_no_emissions_certificate"]


def pick(rows, g, red):
    for r in rows:
        if (g > r[0] or (r[0] == 0 and g == 0)) and (r[1] is None or g <= r[1]):
            return (r[2] or 0) if (red and len(r) == 4) else r[-1]
    return 0


def law(y, c):
    """The Act, from the dated texts of Schedules 1 and 2. c: the inputs as facts."""
    if y < 2015 or "car_first_registration_date" not in c:
        return 0
    yy = min(y, 2026)
    t = T[str(yy)]
    reg = date.fromisoformat(c["car_first_registration_date"])
    if reg >= date(y + 1, 4, 1):
        return 0
    cut = {2015: date(1975, 1, 1), 2016: date(1976, 1, 1)}.get(y, date(y - 40, 1, 1))
    if c.get("car_is_ved_exempt") or reg < cut:
        return 0
    fuel = c.get("car_fuel_type", "PETROL")
    el = fuel == "ELECTRIC"
    g = 0 if el else c.get("car_co2_emissions")
    cert = not c.get("car_has_no_emissions_certificate")
    red = fuel == "ALTERNATIVE_FUEL"
    price = c.get("car_list_price", 0)
    first = reg >= date(y, 4, 1)
    k = y - (reg.year - (reg.month < 4))
    big, small = t["general"]
    if not cert or reg < date(2001, 3, 1):
        if el and y < 2025:
            return 0
        return small if el or c.get("car_engine_size", 0) <= 1549 else big
    if g is None:
        g = -1
    if reg < date(2017, 4, 1):
        if y < 2025 and 0 <= g <= 100:
            return 0
        if g < 0:
            return 0 if y < 2025 else t["glater"][0][-1]
        if first and y < 2017:
            return pick(t["gfirst"], g, red)
        r = pick(t["glater"], g, red)
        if reg < date(2006, 3, 23) and g > 225:
            r = t["k"][0] if red and len(t["k"]) == 2 else t["k"][-1]
        return r
    if first:
        if g == 0 and y < 2025:
            return 0
        if g < 0:
            g = 0
            if y < 2025:
                return 0
        if y >= 2018 and fuel == "DIESEL_NON_RDE2":
            return pick(t["mdiesel"], g, False)
        return pick(t["mfirst"], g, red)
    f = t["flat"]
    lim = 50000 if g == 0 and y >= 2026 else 40000
    dear = price > lim and 1 <= k <= 5
    taxi = c.get("car_is_qualifying_taxi") and y >= 2019
    if y >= 2025:
        if dear and not taxi and (reg >= date(2025, 4, 1) or g != 0):
            return f[1]
        return f[0]
    if g == 0:
        if dear and y <= 2019:
            return f[1] if taxi else f[4]
        return 0
    if dear and not taxi:
        return f[2] if red else f[3]
    return f[0] if red else f[1]


def rcar(r, y, new):
    c = {"car_first_registration_date": (date(y - 45, 1, 1) + timedelta(days=int(46.3 * 365.25 * r.random() ** 0.45))).isoformat()}
    if r.random() < 0.12:
        c["car_first_registration_date"] = r.choice(["2001-02-28", "2001-03-01", "2006-03-22", "2006-03-23", "2017-03-31", "2017-04-01", f"{y-40}-01-01", f"{y-41}-12-31", f"{y}-04-01", f"{y}-03-31", f"{y+1}-03-31", f"{y+1}-04-01", f"{y-5}-04-01", f"{y-6}-03-31", f"{y-6}-04-01"])
    f = r.choice(["PETROL"] * 4 + ["DIESEL_RDE2", "DIESEL_NON_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ALTERNATIVE_FUEL", "ELECTRIC", "ELECTRIC"])
    c["car_fuel_type"] = f
    if f != "ELECTRIC" and r.random() < 0.93:
        c["car_co2_emissions"] = r.choice([0, 1, 50, 51, 100, 101, 110, 120, 130, 131, 150, 165, 175, 185, 200, 201, 225, 226, 255, 256] + [r.randint(0, 330)] * 14)
    c["car_list_price"] = r.choice([0, 12000, 25000, 39999, 40000, 40001, 45000, 50000, 50001, 90000])
    c["car_engine_size"] = r.choice([0, 998, 1500, 1549, 1550, 1998, 3000])
    if r.random() < 0.06: c["car_is_ved_exempt"] = True
    if r.random() < 0.08: c["car_is_qualifying_taxi"] = True
    if new and r.random() < 0.08: c["car_has_no_emissions_certificate"] = True
    return c


def homes(new):
    r = random.Random(71226)
    R = {}
    for y in range(2015, 2031):
        L = []
        for i in range(80):
            kind = r.choice(["single", "couple", "family", "pensioners", "two"])
            ad = {"single": [r.randint(18, 64)], "couple": [40, 38], "family": [36, 35], "pensioners": [r.randint(67, 90), 70], "two": [52, 50, 21]}[kind]
            ps = []
            for a in ad:
                p = {"age": a, "employment_income": 0 if a > 66 else r.choice([0, 9000, 24000, 48000, 130000]), "self_employment_income": r.choice([0, 0, 0, -4000, 12000])}
                if a > 66: p["state_pension"] = r.choice([0, 6000, 9500]); p["private_pension_income"] = r.choice([0, 3000, 30000])
                cc = random.Random(r.random())
                car = rcar(cc, y, True)
                if not new: car.pop("car_has_no_emissions_certificate", None)
                if r.random() < 0.65: p |= car
                ps.append(p)
            if kind == "family": ps += [{"age": 9}, {"age": 4}]
            units = [ps[:2], ps[2:]] if kind == "two" else [ps]
            L.append({"kind": kind, "region": r.choice(["LONDON", "NORTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), "rent": r.choice([0, 7000]), "savings": r.choice([0, 9000]), "units": units})
        R[y] = L
    return R


def run(y, L, outs=OUT):
    from policyengine_uk import Simulation
    pe, bu, hh = {}, {}, {}
    S0 = Simulation(situation={"people": {"a": {"age": {y: 30}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}})
    ok = set(S0.tax_benefit_system.variables)
    for i, h in enumerate(L):
        allp = []
        for j, u in enumerate(h["units"]):
            ns = [f"p{i}_{j}_{k}" for k in range(len(u))]
            for n, p in zip(ns, u): pe[n] = {k: {y: v} for k, v in p.items() if k in ok}
            for n in ns: pe[n].setdefault("age", {y: 40})
            bu[f"b{i}_{j}"] = {"members": ns}; allp += ns
        hh[f"h{i}"] = {"members": allp, **{k: {y: h[k]} for k in ("region", "rent", "savings") if k in h}}
    s = Simulation(situation={"people": pe, "benunits": bu, "households": hh})
    r = {o: [round(float(x), 2) for x in s.calculate(o, y, map_to="household")] for o in outs if o in ok}
    r["car"] = [round(float(x), 4) for x in s.calculate("car_vehicle_excise_duty", y)]
    return r


def one(c, **h): return {"units": [[{"age": 45, **c}]], **h}


def C(reg, g=None, fuel=None, price=None, cc=None, **k):
    d = {"car_first_registration_date": reg}
    for a, b in (("car_co2_emissions", g), ("car_fuel_type", fuel), ("car_list_price", price), ("car_engine_size", cc)):
        if b is not None: d[a] = b
    return d | k


NC, TX, EX = dict(car_has_no_emissions_certificate=True), dict(car_is_qualifying_taxi=True), dict(car_is_ved_exempt=True)


def directed():
    D = {}
    for y in range(2015, 2030):
        d = []
        for cc in (0, 1500, 1548, 1549, 1550, 1551, 2000):
            for reg, pr in ((f"{y}-05-01", 60000), (f"{y+1}-03-31", 20000), ("2010-05-01", 0), (f"{y-1}-05-01", 60000), ("1999-05-01", 0)):
                d.append(("nocert", C(reg, 256, None, pr, cc, **NC)))
            d.append(("nocert electric", C(f"{y-1}-05-01", None, "ELECTRIC", 60000, cc, **NC)))
            d.append(("nocert altfuel no co2", C(f"{y-1}-05-01", None, "ALTERNATIVE_FUEL", 60000, cc, **NC)))
        for off in (-400, -2, -1, 0, 1, 2, 400):
            reg = (date(y - 40, 1, 1) + timedelta(days=off)).isoformat()
            for x in ({}, NC, EX): d.append(("historic", C(reg, 200, None, 0, 2000, **x)))
        for first in range(0, 8):
            for m in ("03-31", "04-01"):
                for pr in (40000, 40001, 50000, 50001):
                    for g, fu in ((150, "PETROL"), (45, "ALTERNATIVE_FUEL"), (None, "ELECTRIC"), (0, "ALTERNATIVE_FUEL"), (0, "PETROL")):
                        for x in ({}, TX):
                            d.append(("dear", C(f"{y-first}-{m}", g, fu, pr, 1600, **x)))
        D[y] = d
    return D


def sweep():
    D = {}
    for y in range(2015, 2028):
        d = []
        for g in range(0, 301, 1):
            for reg, fu in ((f"{y}-06-15", "PETROL"), (f"{y}-06-15", "DIESEL_NON_RDE2"), (f"{y}-06-15", "ALTERNATIVE_FUEL"), ("2005-06-15", "PETROL"), ("2010-06-15", "ALTERNATIVE_FUEL")):
                d.append(("sweep", C(reg, g, fu, 60000, 1600)))
        D[y] = d
    return D


def named():
    return {
        "fuel and co2 omitted, electric car 60k registered 2022": (2023, [one(C("2022-06-01", price=60000))]),
        "fuel ELECTRIC only": (2023, [one(C("2022-06-01", fuel="ELECTRIC", price=60000))]),
        "motor caravan new 2023 260g 2300cc as car": (2023, [one(C("2023-06-01", 260, "DIESEL_NON_RDE2", 60000, 2300))]),
        "motor caravan with nocert": (2023, [one(C("2023-06-01", 260, "DIESEL_NON_RDE2", 60000, 2300, **NC))]),
        "renewal 260g 2010 whole year": (2023, [one(C("2010-06-01", 260))]),
        "same, duty entered 57.92": (2023, [one(C("2010-06-01", 260, car_vehicle_excise_duty=57.92))]),
        "issue 3350: 2000cc 1999 alone": (2026, [one(C("1999-05-01", cc=2000))]),
        "issue 3350: with other home's entry of 100": (2026, [one(C("1999-05-01", cc=2000)), one({"car_vehicle_excise_duty": 100})]),
        "PIP std mobility new 256": (2023, [one(C("2023-06-01", 256) | {"pip_m_category": "STANDARD"})]),
        "PIP enh mobility new 256": (2023, [one(C("2023-06-01", 256) | {"pip_m_category": "ENHANCED"})]),
        "PIP enh mobility new 256 exempt": (2023, [one(C("2023-06-01", 256, **EX) | {"pip_m_category": "ENHANCED"})]),
        "diesel non-RDE2 new 2025 co2 missing": (2025, [one(C("2025-06-01", fuel="DIESEL_NON_RDE2"))]),
        "diesel non-RDE2 new 2025 co2 0": (2025, [one(C("2025-06-01", 0, "DIESEL_NON_RDE2"))]),
        "worked couple 2019": (2019, [{"units": [[{"age": 45, **C("2010-05-01", 145)}, {"age": 45, **C("2017-06-01", fuel="ELECTRIC", price=60000)}]]}]),
        "worked two families 2023": (2023, [{"units": [[{"age": 50, **C("2000-05-01", cc=1549)}, {"age": 50, **C("2023-05-01", 170, "ALTERNATIVE_FUEL")}], [{"age": 22, **C("2023-05-01", 256)}]]}]),
        "worked two families 2023 without child's car": (2023, [{"units": [[{"age": 50, **C("2000-05-01", cc=1549)}, {"age": 50, **C("2023-05-01", 170, "ALTERNATIVE_FUEL")}], [{"age": 22}]]}]),
        "1550cc uncertified missing co2 2023": (2023, [one(C("2023-05-01", cc=1550, **NC)), one(C("2023-05-01", cc=1550))]),
        "nothing about a car": (2023, [one({})]),
        "date only": (2023, [one(C("2022-06-01")), one(C("2010-06-01")), one(C("1999-06-01")), one(C("2023-06-01"))]),
        "facts but no date": (2023, [one({"car_co2_emissions": 256, "car_engine_size": 2000, "car_list_price": 60000, **NC})]),
        "negative inputs": (2023, [one(C("2022-06-01", -5, None, -100, -10)), one(C("2010-06-01", -1)), one(C("2023-06-01", -1))]),
        "accessories 40k/41k": (2023, [one(C("2022-04-01", 120, price=40000)), one(C("2022-04-01", 120, price=41000))]),
        "2014-15": (2014, [one(C("2010-06-01", 260))]),
    }


if __name__ == "__main__" and len(sys.argv) == 2:
    R = {"home": {y: run(y, L) for y, L in homes(True).items()}, "homeold": {y: run(y, L) for y, L in homes(False).items()}}
    R["dir"] = {y: run(y, [one(c) for _, c in L], [])["car"] for y, L in directed().items()}
    R["sweep"] = {y: run(y, [one(c) for _, c in L], [])["car"] for y, L in sweep().items()}
    R["named"] = {k: run(y, L, ["vehicle_excise_duty"]) for k, (y, L) in named().items()}
    json.dump(R, open(sys.argv[1], "w")); sys.exit()


def test_all():
    import pytest
    t = tempfile.mkdtemp(); root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    trees = []
    for i, c in enumerate((MAIN, PREV)):
        subprocess.run(["git", "-C", root, "fetch", "--quiet", "--depth", "1", "origin", c], check=True)
        subprocess.run(["git", "-C", root, "worktree", "add", "--quiet", "--detach", f"{t}/w{i}", c], check=True); trees.append(f"{t}/w{i}")
    trees.append(root)
    open(t + "/w.py", "w").write(open(os.path.abspath(__file__)).read())
    P = [subprocess.Popen([sys.executable, t + "/w.py", f"{t}/{i}.json"], cwd=tree, env=dict(os.environ, PYTHONPATH=tree), stdout=subprocess.DEVNULL, stderr=open(f"{t}/{i}.err", "w")) for i, tree in enumerate(trees)]
    for i, p in enumerate(P):
        if p.wait(): pytest.fail(open(f"{t}/{i}.err").read()[-2500:], pytrace=False)
    M, V, B = [json.load(open(f"{t}/{i}.json")) for i in range(3)]
    out = []
    # 1 prev against head with the new input left out
    n = d = 0
    for y in B["homeold"]:
        for o in B["homeold"][y]:
            for a, b in zip(V["homeold"][y][o], B["homeold"][y][o]): n += 1; d += a != b
    out.append(f"PREV=HEAD without new input: {n} results of {sum(len(L) for L in homes(False).values())} homes, {d} differ")
    # 2 cars against the Act, main against head
    tot = badb = badm = further = 0; ex = []
    for name, src in (("home", homes(True)), ("dir", {y: [one(c) for _, c in L] for y, L in directed().items()}), ("sweep", {y: [one(c) for _, c in L] for y, L in sweep().items()})):
        nt = nb = nm = nf = 0
        for y, L in src.items():
            if y > 2026: continue
            get = (lambda X: X[name][str(y)]["car"]) if name == "home" else (lambda X: X[name][str(y)])
            ps = [p for h in L for u in h["units"] for p in u]
            for p, m, b in zip(ps, get(M), get(B)):
                w = law(y, p); nt += 1; nb += abs(b - w) > .005; nm += abs(m - w) > .005
                if abs(b - w) > abs(m - w) + .005:
                    nf += 1
                if abs(b - w) > .005 and len(ex) < 14: ex.append(f"  {name} {y} {({k[4:]: v for k, v in p.items() if k.startswith('car_')})} main {m} head {b} act {w}")
        out.append(f"{name}: {nt} cars 2015-2026, head off {nb}, main off {nm}, further than main {nf}")
    out += ex
    # 3 homes that move
    for y in B["home"]:
        m, b = M["home"][y], B["home"][y]; q = [bb - mm for mm, bb in zip(m["vehicle_excise_duty"], b["vehicle_excise_duty"])]
        up = [x for x in q if x > .005]; dn = [x for x in q if x < -.005]
        oth = {o: sum(abs(p - r) > .01 for p, r in zip(m[o], b[o])) for o in ("household_benefits", "income_tax", "universal_credit", "pension_credit") if o in m and o in b}
        net = max(abs((bb - mm) + x) for mm, bb, x in zip(m["household_net_income"], b["household_net_income"], q)); tx = max(abs((bb - mm) - x) for mm, bb, x in zip(m["household_tax"], b["household_tax"], q))
        out.append(f"{y}: up {len(up)} max {max(up, default=0)}, down {len(dn)} max {min(dn, default=0)}, others {sum(oth.values())}, net+ved gap {net:.3f}, tax gap {tx:.3f}")
        if int(y) >= 2024:
            S = {}
            hs = homes(True)[int(y)]; ps = [p for h in hs for u in h["units"] for p in u]
            for p, a, c in zip(ps, m["car"], b["car"]):
                if abs(a - c) > .005:
                    reg = p["car_first_registration_date"]; why = "exemptdate" if reg < f"{int(y)-40}-01-01" else "nocert" if p.get("car_has_no_emissions_certificate") else "taxi" if p.get("car_is_qualifying_taxi") and p.get("car_co2_emissions") != 0 else "zero" if p.get("car_co2_emissions") == 0 else "other"
                    if why in ("other",): why += f" {({k[4:]: v for k, v in p.items() if k.startswith('car_')})}"
                    S.setdefault(why, []).append(round(c - a, 2))
            out.append(f"   kinds: {({k: (len(v), min(v), max(v)) for k, v in S.items()})}")
    for k in B["named"]: out.append(f"{k}: main {M['named'][k]['vehicle_excise_duty']} prev {V['named'][k]['vehicle_excise_duty']} head {B['named'][k]['vehicle_excise_duty']}")
    pytest.fail("TABLE\n" + "\n".join(out), pytrace=False)
