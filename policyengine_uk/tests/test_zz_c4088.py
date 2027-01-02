import pytest

# --- draw (pure Python, also read by compare.py)
import random
from datetime import date, timedelta


def homes():
    r = random.Random(4088)
    out = []
    for i in range(650):
        year = 2015 + i % 13 if i < 260 else 2015 + i % 10
        start = date(year, 4, 6)
        kind = r.choice(["lone16", "lone30", "couple", "lone16", "single", "idle", "uc"]) if i < 260 else r.choice(["lone16", "lone30", "couple"])
        n_old = r.choice([0, 1, 1, 2, 2, 3]) if kind != "single" else 0
        n_new = r.choice([0, 0, 1, 1, 2]) if i < 260 else r.choice([1, 1, 1, 2])
        if kind == "single":
            n_new = 0
        kids = []
        for _ in range(n_old):
            top = 16 if i < 260 else 11
            b = start - timedelta(days=r.randint(0, int(top * 365.2)))
            kids.append((b, r.choice([None, 0, 50, 80, 120.5, 175, 210, r.randint(1, 300)])))
        for k in range(n_new):
            span = 20 if r.random() < 0.3 else 380
            b = start + timedelta(days=r.randint(0, span))
            if k and r.random() < 0.5:
                b = kids[-1][0] + timedelta(days=r.randint(0, 6))
            kids.append((b, r.choice([None, 0, 5, 8, 9, 9.5, 10, 12, 60, 150, 200, 320])))
        income = r.choice([0, 6000, 9000, 14000, 21000, 32000, 45000, 60000])
        region = r.choice(["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        out.append(dict(i=i, year=year, kind=kind, kids=[(int(b.strftime("%Y%m%d")), c) for b, c in kids], income=income, region=region))
    # a 15-year-old's care ends in the week of 1 September, beside a birth
    for i in range(650, 690):
        year = 2015 + i % 10
        kids = [(date(year - 15, 3, 10), 100)] + ([(date(year - 3, 5, 1), 50)] if i % 3 else [])
        kids.append((date(year, 9, 1) + timedelta(days=r.randint(-6, 7)), r.choice([5, 60, 95, 100, 200])))
        out.append(dict(i=i, year=year, kind="lone16", kids=[(int(b.strftime("%Y%m%d")), c) for b, c in kids], income=6000, region="LONDON"))
    # charges entered on the parent
    for i in range(690, 710):
        year = 2015 + i % 10
        kids = ([(date(year - 3, 5, 1), None)] if i % 4 else []) + [(date(year, 4, 7) + timedelta(days=r.randint(0, 300)), r.choice([5, 10, 60, 200]))]
        out.append(dict(i=i, year=year, kind="lone16", kids=[(int(b.strftime("%Y%m%d")), c) for b, c in kids], income=6000, region="LONDON", own=100))
    # the same care ending, beside a birth earlier in the summer
    for i in range(710, 730):
        year = 2015 + i % 10
        kids = [(date(year - 15, 3, 10), 100)] + ([(date(year - 3, 5, 1), 50)] if i % 3 else [])
        kids.append((date(year, 7, 20) + timedelta(days=r.randint(0, 42)), r.choice([5, 60, 95, 100, 200])))
        out.append(dict(i=i, year=year, kind="lone16", kids=[(int(b.strftime("%Y%m%d")), c) for b, c in kids], income=6000, region="LONDON"))
    return out


# --- end of draw
NAMES = ["WTC_childcare_element", "working_tax_credit", "child_tax_credit", "tax_credits", "WTC_maximum_rate", "CTC_maximum_rate", "tax_credits_reduction"]


def test_diag():
    import zlib

    from policyengine_uk import Simulation

    lines = []
    for year in range(2015, 2028):
        people, units, houses = {}, {}, {}
        drawn = [h for h in homes() if h["year"] == year]
        for h in drawn:
            n = f"h{h['i']}"
            hours = {"lone16": 16, "lone30": 35, "couple": 16, "single": 35, "idle": 0, "uc": 20}[h["kind"]]
            own = {f"{n}_p": {"age": 35, "weekly_hours": hours, "employment_income": h["income"], "child_tax_credit_reported": 1, "working_tax_credit_reported": 1}}
            if h.get("own"):
                own[f"{n}_p"]["childcare_expenses"] = h["own"] * 52
            if h["kind"] == "couple":
                own[f"{n}_q"] = {"age": 35, "weekly_hours": 16}
            for k, (b, c) in enumerate(h["kids"]):
                age = year - b // 10000 - (b % 10000 > 1006)
                own[f"{n}_c{k}"] = {"age": age, "date_of_birth": b}
                if c is not None:
                    own[f"{n}_c{k}"]["childcare_expenses"] = round(c * 52, 2)
            people.update({a: {x: {year: y} for x, y in v.items()} for a, v in own.items()})
            units[n] = {"members": list(own), "would_claim_uc": {year: h["kind"] == "uc"}}
            if h["i"] % 2 or h["i"] >= 260:
                units[n]["tax_credits_applicable_income"] = {year: h["income"]}
            houses[n] = {"members": list(own), "region": {year: h["region"]}}
        sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
        got = [sim.calculate(x, year) for x in NAMES] + [sim.calculate("household_net_income", year)]
        for k, h in enumerate(drawn):
            bits = zlib.crc32(" ".join(float(g[k]).hex() for g in got).encode())
            pence = [round(float(got[x][k]) * 100) for x in (0, 3, 7)]
            lines.append(f"{h['i']} {pence[0]} {pence[1]} {pence[2]} {bits:08x}")
    # the log keeps the last 90 lines of 400 letters
    packed = [" ; ".join(lines[k : k + 10]) for k in range(0, len(lines), 10)]
    raise AssertionError("\n".join("DIAG " + x for x in packed))
