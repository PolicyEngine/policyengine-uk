import random, datetime
CAT = ["NONE", "STANDARD", "ENHANCED"]
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
ROUTES = ["none", "zero", "cat", "m", "total", "total_dl", "m_dl", "cat_m", "cat_total_dl", "old_cat", "old_m", "old_total", "old_total_dl",
          "adp_cat", "adp_m", "adp_total", "adp_total_dl", "tr_m", "tr_total", "tr_total_dl", "back_m", "back_total", "pts", "adp_old_cat"]
# weekly rates: PIP daily living std/enh, mobility std/enh are read from the parameters in the test
def dates(r, y):
    k = r.random()
    d = lambda a, b: (a + datetime.timedelta(days=r.randrange((b - a).days))).isoformat()
    D = datetime.date
    if k < .08: return d(D(y - 45, 1, 1), D(y - 36, 1, 1))
    if k < .10: return r.choice([f"{y-41}-12-31", f"{y-40}-01-01"])
    if k < .20: return d(D(1985, 1, 1), D(2001, 3, 1))
    if k < .23: return r.choice(["2001-02-28", "2001-03-01", "2006-03-22", "2006-03-23", "2017-03-31", "2017-04-01"])
    if k < .40: return d(D(2001, 3, 1), min(D(2017, 4, 1), D(y + 1, 4, 1)))
    if k < .62: return d(D(y, 4, 1), D(y + 1, 4, 1))
    if k < .66 and y >= 2019: return r.choice(["2020-03-11", "2020-03-12", "2020-03-20", "2020-04-01"])
    if k < .70 and y >= 2024: return r.choice(["2025-03-31", "2025-04-01"])
    if k < .72: return f"{y+1}-04-01"
    lo = D(2017, 4, 1) if y >= 2018 else D(2010, 1, 1)
    return d(lo, D(y + 1, 4, 1))
def car(r, y):
    fuel = r.choices(["PETROL", "DIESEL_RDE2", "DIESEL_NON_RDE2", "ALTERNATIVE_FUEL", "ELECTRIC"], [30, 10, 14, 14, 32])[0]
    c = dict(reg=dates(r, y), fuel=fuel, nofig=r.random() < .33, caravan=r.random() < .16, taxi=r.random() < .07,
             engine=0 if fuel == "ELECTRIC" else r.choice([999, 1549, 1549, 1550, 1550, 1998, 3000]),
             price=r.choice([0, 12000, 22000, 39999, 40000, 40001, 45000, 50000, 50001, 60000, 90000]),
             co2=r.choice([1, 50, 51, 75, 76, 90, 91, 100, 101, 110, 111, 120, 121, 130, 131, 140, 141, 150, 151, 165, 166, 170, 171, 175, 176, 185, 186, 190, 191, 200, 201, 225, 226, 255, 256, 300]))
    # how a zero-emission car is entered
    c["how"] = r.choice(["fuel", "fuel", "both", "zero"]) if fuel == "ELECTRIC" else ""
    return c
def make(y, ra, rb, n, salt):
    r = random.Random(f"repair-{y}-{ra}-{rb}-{salt}")
    homes = []
    for _ in range(n):
        ppl = []
        size = r.choice([2, 2, 3])
        for i in range(size):
            route = [ra, rb, "none"][i]
            m, d = r.choice([0, 1, 1, 1, 2]), r.choice([0, 1, 2])
            if route in ("none", "zero"): m = d = 0
            p = dict(route=route, m=m, d=d, om=r.choice([0, 1, 2, 2, 2]), od=r.choice([0, 1, 2]),
                     weeks=r.choice([52, 52, 52, 365 / 7, 56, 48, 26]), whole=r.random() < .3,
                     age=r.choice([19, 34, 44, 58, 71]), inc=r.choice([0, 9000, 26000, 61000]), loss=r.choice([0, 0, -4000]),
                     car=car(r, y) if r.random() < (.8 if i == 0 else .6) else None, answered=r.random() < .3)
            ppl.append(p)
        # one qualifying car for each standard mobility award: own car, or that of another adult without an award (nominee)
        for i, p in enumerate(ppl): p["q"] = False
        for i, p in enumerate(ppl):
            if p["m"] and r.random() < .75:
                if p["car"]: p["q"] = True
                else:
                    o = [x for x in ppl if x["car"] and not x["m"] and not x["q"]]
                    if o: o[0]["q"] = p["m"]
        for p in ppl:
            if p["q"] is True: p["q"] = p["m"]
            p["q"] = int(p["q"])   # 0 none, 1 half rate, 2 exempt
        homes.append(dict(nation="SCOTLAND" if ra[:3] in ("adp", "tr_") or rb[:3] in ("adp", "tr_") else r.choice(NATIONS), ppl=ppl))
    return homes
def pairs(y):
    r = random.Random(f"repair-pairs-{y}")
    out = [(a, "none") for a in ROUTES]
    while len(out) < len(ROUTES) + 22:
        a, b = r.choice(ROUTES[1:]), r.choice(ROUTES[1:])
        if (a, b) not in out: out.append((a, b))
    return out + [("total", "m"), ("adp_total", "adp_m")]
import base64, json, zlib
import pytest
from policyengine_uk import Simulation


def award(p, y, M, DL):
    m, d, w = p["m"], p["d"], p["weeks"]
    a = lambda x: round(x * w) if p["whole"] else x * w
    now = lambda **k: {i: {y: j} for i, j in k.items()}
    e = y - 2
    old = {"pip_m_category": {e: CAT[p["om"]]}, "pip_dl_category": {e: CAT[p["od"]]}}
    back = {"adp_mobility_category": {e: CAT[p["om"]]}, "adp_daily_living_category": {e: CAT[p["od"]]}}
    mm, dd = a(M[m]), a(DL[d])
    t = mm + dd
    tr = dict(old, **now(has_transferred_to_adp=True))
    return {
        "none": lambda: {}, "zero": lambda: now(pip_m=0), "cat": lambda: now(pip_m_category=CAT[m], pip_dl_category=CAT[d]),
        "m": lambda: now(pip_m=mm), "total": lambda: now(pip=t), "total_dl": lambda: now(pip=t, pip_dl=dd), "m_dl": lambda: now(pip_m=mm, pip_dl=dd),
        "cat_m": lambda: now(pip_m_category=CAT[m], pip_m=mm), "cat_total_dl": lambda: now(pip_m_category=CAT[m], pip=t, pip_dl=dd),
        "old_cat": lambda: {"pip_m_category": {e: CAT[m]}, "pip_dl_category": {e: CAT[d]}},
        "old_m": lambda: old | now(pip_m=mm), "old_total": lambda: old | now(pip=t), "old_total_dl": lambda: old | now(pip=t, pip_dl=dd),
        "adp_cat": lambda: now(adp_mobility_category=CAT[m], adp_daily_living_category=CAT[d], has_transferred_to_adp=True),
        "adp_m": lambda: now(adp_mobility=mm), "adp_total": lambda: now(adult_disability_payment=t), "adp_total_dl": lambda: now(adult_disability_payment=t, adp_daily_living=dd),
        "tr_m": lambda: tr | now(adp_mobility=mm), "tr_total": lambda: tr | now(adult_disability_payment=t), "tr_total_dl": lambda: tr | now(adult_disability_payment=t, adp_daily_living=dd),
        "back_m": lambda: back | now(pip_m=mm), "back_total": lambda: back | now(pip=t),
        "pts": lambda: now(pip_m_points=[0, 8, 12][m], pip_dl_points=[0, 8, 12][d]),
        "adp_old_cat": lambda: {"adp_mobility_category": {e: CAT[m]}, "adp_daily_living_category": {e: CAT[d]}},
    }[p["route"]]()


def situation(y, homes, system):
    pip = system.parameters.gov.dwp.pip
    f = lambda node: float(node(f"{y}-06-01"))
    M = [0, f(pip.mobility.standard), f(pip.mobility.enhanced)]
    DL = [0, f(pip.daily_living.standard), f(pip.daily_living.enhanced)]
    P, B, H = {}, {}, {}
    for h, home in enumerate(homes):
        names = []
        for i, p in enumerate(home["ppl"]):
            n = f"h{h}p{i}"
            names.append(n)
            row = dict(age=p["age"], employment_income=p["inc"], self_employment_income=p["loss"])
            c = p["car"]
            if c:
                row.update(car_first_registration_date=c["reg"], car_list_price=c["price"], car_engine_size=c["engine"], car_is_qualifying_taxi=c["taxi"],
                           car_has_no_emissions_certificate=c["nofig"], car_is_motor_caravan=c["caravan"], car_is_ved_exempt=p["q"] == 2)
                row["car_fuel_type"] = "PETROL" if c["how"] == "zero" else c["fuel"]
                row["car_co2_emissions"] = (0 if c["how"] in ("both", "zero") else -1) if c["fuel"] == "ELECTRIC" else (-1 if c["nofig"] else c["co2"])
                if p["answered"]:
                    row["car_ved_reduction"] = "YES" if p["q"] == 1 else "NO"
            row = {k: {y: v} for k, v in row.items() if k in system.variables}
            row.update(award(p, y, M, DL))
            P[n] = row
        B[f"b{h}"] = {"members": names[:2]}
        if names[2:]:
            B[f"c{h}"] = {"members": names[2:]}
        H[f"h{h}"] = {"members": names, "country": {k: home["nation"] for k in (y - 2, y)}}
    return dict(people=P, benunits=B, households=H)


SYSTEM = Simulation(situation={"people": {"a": {"age": {2026: 40}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"]}}}).tax_benefit_system


CAR = dict(reg="2022-05-01", fuel="PETROL", nofig=True, caravan=False, taxi=False, engine=1550, price=22000, co2=200, how="")
STATES = [(d, om, od, pm, w) for d in range(3) for om in range(3) for od in range(3) for pm in range(3) for w in (52, 365 / 7, 56, 26)]


def pair_homes(a, b):
    homes = []
    for d, om, od, pm, w in STATES:
        x = dict(route=a, m=1, d=d, om=om, od=od, weeks=w, whole=False, age=44, inc=0, loss=0, car=CAR, answered=False, q=1)
        z = dict(x, route=b, m=pm, d=(d + om) % 3, om=(od + 1) % 3, od=om, weeks=52, car=None, q=0)
        homes.append(dict(nation="SCOTLAND" if a[:3] in ("adp", "tr_") or b[:3] in ("adp", "tr_") else "ENGLAND", ppl=[x, z]))
    return homes


@pytest.mark.parametrize("a", ROUTES[2:])
def test_pairs(a):
    out = {}
    for b in ROUTES:
        s = Simulation(situation=situation(2026, pair_homes(a, b), SYSTEM))
        v = [round(float(x), 2) for x in s.calculate("car_vehicle_excise_duty", 2026)][::2]
        out[b] = [i for i, x in enumerate(v) if x != 200]
    raise AssertionError(f"DATA {a} " + base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode() + " END")
