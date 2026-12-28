"""A throwaway look at made-up homes. It ends red on purpose, to print its table."""

import random

import pytest

YEARS = (2019, 2022, 2024, 2025)
KINDS = (
    ["scots"] * 100 + ["leave"] * 80 + ["wpa"] * 60 + ["owner"] * 40
    + ["plain"] * 60 + ["control"] * 60
)


def draw():
    r = random.Random(20261227)
    money = lambda lo, hi: round(r.uniform(lo, hi), 2)
    homes = []
    for i, kind in enumerate(KINDS):
        h = {"i": i, "kind": kind, "year": r.choice(YEARS), "loan": 0}
        h["nation"] = r.choice(["ENGLAND", "WALES", "SCOTLAND"])
        h["shape"] = r.choice(["lone", "carer", "couple"])
        what = r.choice(["iidb", "iidb", "war", "war", "gip", "sda", "none2"])
        if kind == "scots":
            h["nation"], h["shape"] = "SCOTLAND", r.choice(["carer", "couple", "lonecarer"])
        if kind == "leave":
            h["shape"] = r.choice(["lone", "couple"])
        if kind == "wpa":
            h["shape"] = "lone"
        if kind == "control":
            what = "nothing"
            if r.random() < 0.25:
                h["nation"], what = "NORTHERN_IRELAND", "iidb"
        n = 2 if h["shape"] == "couple" else 1
        A = [{} for _ in range(n)]
        if h["shape"] in ("carer", "couple", "lonecarer"):
            A[0]["ca"] = 1
            if n == 2 and r.random() < 0.25:
                A[1]["ca"] = 1
        for a in A:
            if r.random() < 0.4:
                a["pay"] = money(3, 95)
            if r.random() < 0.2:
                a["pension"] = money(2, 50)
            if r.random() < 0.08:
                a["blind"] = 1
            if r.random() < 0.08:
                a["pip"] = 1
        a = A[-1]
        if kind == "leave" or (kind == "control" and h["shape"] != "carer" and r.random() < 0.3):
            a.pop("pay", 0)
            a.pop("ca", 0) if n == 2 else 0
            how = r.choice(["smp", "smp", "facts", "spp"])
            if how == "smp":
                a["leave"] = ("smp", money(50, 140), r.choice([10, 20, 30, 39]))
            if how == "facts":
                w = r.choice([130, 140, 150])
                a["leave"] = ("facts", w, r.choice([10, 20, 33]))
            if how == "spp":
                a["leave"] = ("spp", money(60, 140), 2)
        if kind == "wpa" or (kind == "control" and h["shape"] == "lone" and r.random() < 0.5):
            A[0]["wpa"] = money(4, 110)
        b = r.choice(A)
        if what == "none2":
            what = "two"
        if what == "sda" and (b.get("ca") or b.get("wpa")):
            what = "iidb"
        if what in ("iidb", "two"):
            b["iidb"] = money(5, 120)
        if what in ("war", "two"):
            b["war"] = money(4, 120)
        if what == "gip":
            b["war"], b["gip"] = money(4, 60), money(4, 60)
        if what == "sda":
            b["sda"] = 1
        if b.get("war") and r.random() < 0.2:
            b["mob"] = 70.0
        if h["shape"] == "lone" and kind in ("plain", "wpa") and r.random() < 0.15:
            b["wwp"] = money(5, 60)
        if h["shape"] == "lone" and kind == "plain" and r.random() < 0.25 and not b.get("sda"):
            b["ma"] = (money(60, 145), r.choice([8, 20, 39]))
            b.pop("pay", 0)
        if kind == "owner":
            h["loan"] = r.choice([40_000, 90_000, 150_000, 200_000])
        h["adults"] = A
        homes.append(h)
    return homes


def person(a, n):
    p = {
        "age": 36 + n, "is_claimant_or_partner": True,
        "care_hours": 35 if a.get("ca") else 0,
        "would_claim_carers_allowance": bool(a.get("ca")),
        "hours_worked": 520 if a.get("pay") else 0,
        "employment_income": 52 * a.get("pay", 0),
        "private_pension_income": 52 * a.get("pension", 0),
        "is_blind": bool(a.get("blind")), "pip_m": 52 * 25.0 if a.get("pip") else 0,
        "income_support_reported": 4000 if n == 0 else 0,
        "widowed_parents_allowance_reported": 52 * a.get("wpa", 0),
        "iidb_reported": 52 * a.get("iidb", 0), "sda_reported": a.get("sda", 0),
        "afcs_reported": 52 * (a.get("war", 0) + a.get("gip", 0) + a.get("mob", 0)),
        "afcs_guaranteed_income_payment": 52 * a.get("gip", 0),
        "war_pension_mobility_supplement": 52 * a.get("mob", 0),
        "war_widows_pension_reported": 52 * a.get("wwp", 0),
    }
    if a.get("ma"):
        p["maternity_allowance_reported"] = a["ma"][0] * a["ma"][1]
        p["maternity_allowance_weeks"] = a["ma"][1]
    if a.get("leave"):
        how, rate, weeks = a["leave"]
        if how == "smp":
            p["statutory_maternity_pay"] = rate * weeks
        if how == "spp":
            p["statutory_paternity_pay"] = rate * weeks
    return p


def look(homes, y):
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    people, units, houses = {}, {}, {}
    for h in homes:
        k, names = h["i"], []
        for n, a in enumerate(h["adults"]):
            p = person(a, n)
            if a.get("leave", [0])[0] == "facts":
                f = "statutory_maternity_pay_"
                p |= {
                    f + "average_weekly_earnings": a["leave"][1],
                    f + "continuous_employment": True, f + "qualifying_year": y,
                    f + "earnings_related_weeks": 6, f + "later_weeks": a["leave"][2],
                }
            people[f"a{k}_{n}"] = {v: {y: x} for v, x in p.items() if v in system.variables}
            names.append(f"a{k}_{n}")
        if h["shape"] in ("lone", "lonecarer"):
            people[f"c{k}"] = {"age": {y: 3}}
            names.append(f"c{k}")
        units[f"u{k}"] = {
            "members": names, "would_claim_IS": {y: True}, "would_claim_uc": {y: False},
            "would_claim_pc": {y: False},
        }
        if h["loan"]:
            s = "support_for_mortgage_interest_"
            units[f"u{k}"] |= {s + "loan_capital": {y: h["loan"]}, s + "months_on_benefit": {y: 12}}
        region = "NORTH_WEST" if h["nation"] == "ENGLAND" else h["nation"]
        houses[f"h{k}"] = {"members": names, "country": {y: h["nation"]}, "region": {y: region}}
    sim = Simulation(situation={"people": people, "benunits": units, "households": houses})
    got = [
        sim.calculate(v, y).tolist()
        for v in ("income_support", "support_for_mortgage_interest_loan")
    ]
    pay = ["carers_allowance_supplement", "scottish_carer_supplement"]
    supp = sum(sim.calculate(v, y, map_to="benunit") for v in pay).tolist()
    ca = sum(
        sim.calculate(v, y, map_to="benunit") for v in ("carers_allowance", "carer_support_payment")
    ).tolist()
    return [
        f"{h['i']}:" + ",".join(f"{x:.2f}" for x in row)
        for h, *row in zip(homes, *got, ca, supp)
    ]


@pytest.mark.parametrize("year", YEARS)
def test_check(year):
    out = look([h for h in draw() if h["year"] == year], year)
    lines = [f"CH {year} " + " ".join(out[k : k + 9]) for k in range(0, len(out), 9)]
    pytest.fail("start\n" + "\n".join(lines), pytrace=False)
