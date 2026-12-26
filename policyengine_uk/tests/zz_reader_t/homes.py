"""Made-up homes (whole pence) and the hand sums from the law, in integer pence."""
import math, random
LIMITS = [50_000, 50_270, 60_000, 80_000, 100_000, 125_140, 200_000, 260_000, 150_000, 110_000, 240_000, 60_200, 70_000, 75_000, 55_000]
PA = {2015: 10600, 2016: 11000, 2017: 11500, 2018: 11850, 2019: 12500, 2020: 12500}
def aa_rules(y):
    if y < 2020: return 40000, 10000, 110000, 150000
    if y < 2023: return 40000, 4000, 200000, 240000
    return 60000, 10000, 200000, 260000
REG = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
def draw_gift(r, base):
    k = r.random()
    if k < .1: return r.choice([100, 200, 13, 113, 1])
    if k < .55: return r.randint(1, 2_000_000)
    if k < .85: return r.randint(1, max(2, base))
    if k < .95: return base + r.randint(-100, 5_000_000)
    return r.randint(1, 30_000_000)
def person(r, y, donor, adult=True, pence=None):
    p = dict(age=r.choice([26, 34, 41, 48, 57, 63, 68, 79, 91]) , pay=0, sav=0, div=0, pen=0, prop=0, loss=0, gift=0, ga=0, emp=0, ras=0, er=0, cg=0)
    pence = r.random() < .5 if pence is None else pence
    q = (lambda x: x) if pence else (lambda x: (x // 100) * 100)
    p["pence"] = pence
    kind = r.random()
    base = q(int(100 * math.exp(r.gauss(11.2, .7))))
    p["target"] = ""
    if donor:
        p["gift"] = q(draw_gift(r, base)) or 100
        if r.random() < .3: p["ga"] = 4 * (q(r.randint(100, 600_000)) // 4)
        if r.random() < .25: p["ras"] = q(r.randint(100, 2_000_000))
        if r.random() < .25: p["emp"] = q(r.randint(100, 2_000_000))
        if r.random() < .3: p["er"] = q(r.randint(100, 4_000_000))
        if r.random() < .06: p["loss"] = q(r.randint(100, 2_000_000))
        if r.random() < .5:
            L = r.choice(LIMITS) * 100; d = r.choice([0, 0, 0, 0, 100, -100, 1, -1])
            base = L + d + p["gift"] + p["ga"] * 5 // 4 + p["ras"] + p["emp"] + p["loss"]
            p["target"] = f"{L//100}{d/100:+.2f}"
    left = base
    if kind < .1 and not (p["ras"] or p["emp"] or p["loss"]):   # savings and dividends only
        p["div"] = q(int(left * r.random())); p["sav"] = left - p["div"]
    else:
        if r.random() < .3: p["div"] = min(left, q(r.randint(1, 3_000_000)))
        left -= p["div"]
        if r.random() < .3: p["sav"] = min(left, q(r.randint(1, 1_500_000)))
        left -= p["sav"]
        if p["age"] > 65 and not (p["ras"] or p["emp"]): p["pen"] = left
        else: p["pay"] = left
    # contributions stay inside the pay, so relief is the whole of them
    room = p["pay"]
    p["ras"] = min(p["ras"], max(0, room)); room -= p["ras"]
    p["emp"] = min(p["emp"], max(0, room - p["loss"]))
    p["loss"] = min(p["loss"], max(0, p["pay"] - p["emp"]))
    if p["age"] >= 75: p["ras"] = p["emp"] = p["er"] = 0
    if r.random() < .05: p["cg"] = q(r.randint(1_000_000, 8_000_000))
    return p
def limit_home(r, y):
    d = person(r, y, True, pence=True)
    while not d["target"]: d = person(r, y, True, pence=True)
    return d
def twin_couple(r, y, reform):
    a = dict(age=45, pay=0, sav=0, div=0, pen=0, prop=0, loss=0, gift=0, ga=0, emp=0, ras=0, er=0, cg=0, pence=r.random() < .5, target="")
    b = dict(a); q = (lambda x: x) if a["pence"] else (lambda x: x // 100 * 100)
    top = {"ma": 7_000_000, "hitc": 9_000_000}.get(reform, 25_000_000)
    a["gift"] = q(r.choice([r.randint(1, 300_000), r.randint(1, 5_000_000)]))
    L = r.choice([5_027_000, 5_000_000, 6_000_000, 8_000_000, 10_000_000, 12_514_000, r.randint(500_000, top), r.randint(500_000, top)])
    a["pen"] = L + a["gift"] + (r.choice([0, 0, 1, -1, 100, -100]))
    b["pen"] = q(r.choice([0, r.randint(0, 1_300_000), r.randint(0, 3_000_000), r.randint(0, top)]))
    if r.random() < .3: b["gift"] = min(b["pen"], q(r.randint(1, 1_000_000)))
    if r.random() < .3: a["ga"] = 4 * (q(r.randint(100, 300_000)) // 4)
    if r.random() < .3: b["sav"] = q(r.randint(1, 600_000))
    fam = [a, b]; r.shuffle(fam)
    kids = [dict(age=r.choice([1, 3, 4]), div=0) for _ in range(r.choice([0, 1, 2]) if reform == "ma" else r.choice([1, 2]))]
    return dict(region=r.choice(REG), fams=[dict(adults=fam, kids=kids, opt=False, married=True)])
def without_gift(homes):
    out = []
    for h in homes:
        fams = []
        for f in h["fams"]:
            ad = []
            for a in f["adults"]:
                a = dict(a); a["pen"] -= a["gift"]; a["gift"] = 0; ad.append(a)
            fams.append(dict(f, adults=ad))
        out.append(dict(h, fams=fams))
    return out
def draw_limits(y, n, seed):
    r = random.Random(seed * 10000 + y); homes = []
    for h in range(n):
        a = [limit_home(r, y)]
        if r.random() < .5: a.append(person(r, y, False))
        homes.append(dict(region=r.choice(REG), fams=[dict(adults=a, kids=[dict(age=r.choice([2, 3, 9]), div=0) for _ in range(r.randint(0, 2))], opt=r.random() < .1, married=len(a) > 1)]))
    return homes
def draw(y, n, seed):
    r = random.Random(seed * 10000 + y); homes = []
    for h in range(n):
        fams = []
        for f in range(1 + (r.random() < .12)):
            two = r.random() < .6
            a = [person(r, y, True)] + ([person(r, y, r.random() < .3)] if two else [])
            if two and r.random() < .15:     # second income just around the donor's income after the gift
                d = a[0]; ani = max(0, d["pay"]+d["pen"]+d["sav"]+d["div"]-d["loss"]-d["emp"]-d["gift"])-d["ga"]*5//4-d["ras"]
                if ani > 0: a[1].update(pay=max(0, ani + r.choice([0, 0, 1, -1, 100, 20000, -20000])), sav=0, div=0, pen=0, prop=0, loss=0, emp=0, ras=0, ga=0, gift=0, er=0, age=min(a[1]["age"], 63))
            r.shuffle(a)
            kids = []
            if r.random() < .65:
                for _ in range(r.randint(1, 3)): kids.append(dict(age=r.choice([1, 2, 3, 5, 9, 13]), div=0))
                if r.random() < .12:
                    kids.append(dict(age=17, div=r.randint(5_000_000, 12_000_000) // 100 * 100))
            fams.append(dict(adults=a, kids=kids, opt=r.random() < .25, married=two and r.random() < .7))
        homes.append(dict(region=r.choice(REG), fams=fams))
    return homes
def situation(y, homes, claim_ma=False):
    P, B, H, rows = {}, {}, {}, []
    for i, h in enumerate(homes):
        hm = []
        for j, f in enumerate(h["fams"]):
            m = []
            for k, a in enumerate(f["adults"]):
                n = f"h{i}f{j}a{k}"; m.append(n); rows.append((i, j, "a", k))
                e = dict(age=a["age"], employment_income=a["pay"]/100, savings_interest_income=a["sav"]/100, dividend_income=a["div"]/100, private_pension_income=a["pen"]/100, charitable_investment_gifts=a["gift"]/100, gift_aid=a["ga"]/100, employee_pension_contributions=a["emp"]/100, personal_pension_contributions=a["ras"]/100, employer_pension_contributions=a["er"]/100, trading_loss=a["loss"]/100, capital_gains=a["cg"]/100, is_claimant_or_partner=True, is_parent=bool(f["kids"]), would_claim_marriage_allowance=claim_ma, student_loan_plan=("PLAN_2" if a["age"] < 40 else "NONE"), student_loan_balance=(50000 if a["age"] < 40 else 0))
                P[n] = {x: {y: v} for x, v in e.items()}
            for k, c in enumerate(f["kids"]):
                n = f"h{i}f{j}c{k}"; m.append(n); rows.append((i, j, "c", k))
                P[n] = {x: {y: v} for x, v in dict(age=c["age"], dividend_income=c["div"]/100, is_claimant_or_partner=False, is_parent=False).items()}
                if c["age"] == 17: P[n]["current_education"] = {y: "UPPER_SECONDARY"}
            B[f"b{i}_{j}"] = dict(members=m, is_married={y: f["married"]}, would_claim_child_benefit={y: True}, child_benefit_opts_out={y: f["opt"]})
            hm += m
        H[f"h{i}"] = dict(members=hm, region={y: h["region"]})
    return dict(people=P, benunits=B, households=H), rows
def law(y, a):
    """ANI, net income after Step 2 (pence)."""
    comps = a["pay"] + a["sav"] + a["div"] + a["pen"] + a["prop"]
    step2 = max(0, comps - a["emp"] - a["loss"] - a["gift"])
    return step2 - a["ga"] * 5 / 4 - a["ras"], step2
def pa_law(y, ani):
    amt = PA.get(y, 12570); ex = max(0, ani - 100_000_00)
    return max(0, math.ceil(amt - ex / 200 - 1e-9))
def aa_law(y, a, step2):
    if y < 2016: return 40000
    std, low, thr, adj = aa_rules(y)
    ai = step2 + a["emp"] + a["er"]; ti = step2 - a["ras"]
    if ai > adj * 100 and ti > thr * 100: return max(low, std - math.floor((ai - adj * 100) / 200 + 1e-9))
    return std
def charge_pct(y, ani, cont=False):
    lo, w = (50000, 10000) if y < 2024 else (60000, 20000)
    x = min(100, max(0, (ani - lo * 100) / w))
    return x if cont else math.floor(x + 1e-9)
