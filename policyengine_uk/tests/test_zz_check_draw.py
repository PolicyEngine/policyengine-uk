"""Throwaway: made-up homes in the separate states of the year, printed packed."""
import base64, json, lzma, random

COUNCILS = ["MERTON", "NEWHAM", "WESTMINSTER", "KINGSTON_UPON_THAMES"]
PLAN = [("WALES", 850)] + [(c, 80) for c in COUNCILS] + [
    ("SCOTLAND", 95), ("OXFORD", 65), ("LEEDS", 60), ("BIRMINGHAM", 50), ("NORTHERN_IRELAND", 40)]
REGION = {"WALES": "WALES", "SCOTLAND": "SCOTLAND", "NORTHERN_IRELAND": "NORTHERN_IRELAND",
          "OXFORD": "SOUTH_EAST", "LEEDS": "YORKSHIRE", "BIRMINGHAM": "WEST_MIDLANDS"}


def trade(r):
    band = r.choices(["loss", "low", "middling", "high"], [6, 42, 34, 18])[0]
    return {"loss": lambda: r.choice([0, -r.randint(100, 4000)]), "low": lambda: r.randint(50, 6000),
            "middling": lambda: r.randint(6000, 14000), "high": lambda: r.randint(14000, 42000)}[band]()


def homes():
    r = random.Random(20201227)
    out = []
    for area, count in PLAN:
        for i in range(count):
            shape = r.choices(["single", "couple", "lone", "family", "pensioner", "mixed"], [32, 17, 14, 21, 6, 10])[0]
            trader = r.random() < 0.72
            ps = []
            for j in range(2 if shape in ("couple", "family", "mixed") else 1):
                p = dict(age=r.randint(20, 62), hours=52 * r.choice([8, 16, 20, 25, 30, 35, 40, 48]))
                if j == 0 and trader:
                    p["trade"] = trade(r)
                    if r.random() < 0.12:
                        p["pay"] = r.randint(400, 9000)
                    if r.random() < 0.05:
                        p["startup"] = True
                elif j == 1 and r.random() < 0.2:
                    p["trade"] = trade(r)
                elif r.random() < 0.5:
                    p["pay"] = r.randint(800, 32000)
                else:
                    p["hours"] = 0
                if r.random() < 0.07:
                    p["pension"] = r.randint(200, 5000)
                if r.random() < 0.05:
                    p["pip"] = True
                if r.random() < 0.10:
                    p["contrib"] = r.randint(100, 1500)
                ps.append(p)
            if len(ps) == 2:
                ps[1]["age"] = min(62, max(20, ps[0]["age"] + r.randint(-8, 8)))
            if shape == "mixed":
                ps[0]["age"] = r.randint(55, 64)
                ps[1] = dict(age=r.randint(67, 72), hours=0, state=r.choice([0, 0, r.randint(1000, 9000)]))
            if shape == "pensioner":
                ps[0].update(age=r.randint(67, 80), state=r.randint(3000, 9000))
            kids = [r.randint(0, 16) for _ in range(r.choice([1, 1, 2, 2, 3, 4]))] if shape in ("lone", "family") else []
            tenure = r.choice(["OWNED_OUTRIGHT", "OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_FROM_COUNCIL", "RENT_FROM_COUNCIL", "RENT_PRIVATELY"])
            top = 330 if area in COUNCILS else 170
            others = []
            if r.random() < 0.16:
                kind = r.choice(["worker", "trader", "traders", "idle"])
                for _ in range(2 if kind == "traders" else 1):
                    q = dict(age=r.randint(21, 34), hours=0 if kind == "idle" else 1820)
                    if kind == "worker":
                        q["pay"] = r.randint(3000, 24000)
                    if kind[:6] == "trader" and not (kind == "traders" and others):
                        q["trade"] = r.choice([0, r.randint(200, 12000)])
                    others.append(q)
            out.append(dict(area=area, shape=shape, people=ps, kids=kids, tenure=tenure,
                            rent=52 * r.randint(45, top) if tenure[:4] == "RENT" else 0, tax=r.randint(650, 3100),
                            savings=r.choice([0, 0, 0, 0, r.randint(200, 5999), r.randint(6000, 15999), r.randint(6000, 15999), r.randint(16001, 30000)]),
                            claim=r.random() < 0.93, others=others))
    return out


def facts(p, year, no_floor):
    d = {"age": p["age"], "hours_worked": p["hours"], "self_employment_income": p.get("trade", 0),
         "employment_income": p.get("pay", 0), "private_pension_income": p.get("pension", 0),
         "state_pension_reported": p.get("state", 0), "personal_pension_contributions": p.get("contrib", 0),
         "uc_is_in_startup_period": bool(no_floor or p.get("startup", False))}
    if p.get("pip"):
        d["pip_dl_category"] = "STANDARD"
    return {k: {year: v} for k, v in d.items()}


def situation(year, no_floor=False):
    P, B, H = {}, {}, {}
    for n, h in enumerate(homes()):
        family = []
        for j, p in enumerate(h["people"]):
            P[f"p{n}_{j}"] = facts(p, year, no_floor)
            family.append(f"p{n}_{j}")
        for j, age in enumerate(h["kids"]):
            P[f"c{n}_{j}"] = {"age": {year: age}}
            family.append(f"c{n}_{j}")
        B[f"b{n}"] = {"members": family, "would_claim_uc": {year: h["claim"]}}
        everybody = list(family)
        if h["others"]:
            second = []
            for j, p in enumerate(h["others"]):
                P[f"o{n}_{j}"] = facts(p, year, no_floor)
                second.append(f"o{n}_{j}")
            B[f"ob{n}"] = {"members": second, "would_claim_uc": {year: True}}
            everybody += second
        H[f"h{n}"] = {"members": everybody, "region": {year: REGION.get(h["area"], "LONDON")}, "council_tax": {year: h["tax"]},
                      "rent": {year: h["rent"]}, "savings": {year: h["savings"]}, "tenure_type": {year: h["tenure"]}}
        if h["area"] not in ("WALES", "SCOTLAND", "NORTHERN_IRELAND"):
            H[f"h{n}"]["local_authority"] = {year: h["area"]}
    return {"people": P, "benunits": B, "households": H}


def results(year, no_floor=False, uplift=None):
    import numpy as np
    from policyengine_uk import Simulation

    reform = None
    if uplift is not None:
        reform = {"gov.dwp.universal_credit.standard_allowance.temporary_increase.months": {f"{year}-01-01.{year}-12-31": uplift}}
    sim = Simulation(situation=situation(year, no_floor), reform=reform)
    pence = lambda v: np.rint(np.asarray(sim.calculate(v, year, map_to="household"), dtype=float) * 100).astype(int)
    return [pence(v) for v in ("council_tax_benefit", "universal_credit", "household_net_income")]


def pack(d):
    s = base64.b85encode(lzma.compress(json.dumps(d, separators=(",", ":")).encode(), preset=9)).decode()
    return "packed\n" + "\n".join("~" + s[i:i + 390] for i in range(0, len(s), 390)) + "\n~~end"


def apart(base, other):
    """Only what differs from the year as it stands."""
    import numpy as np

    at = np.flatnonzero(np.any([a != b for a, b in zip(base, other)], axis=0))
    c, u, n = [(b - a)[at] for a, b in zip(base, other)]
    return [np.diff(at, prepend=0).tolist(), c.tolist(), u.tolist(), (n - c - u).tolist()]


def show(d):
    import pytest

    pytest.fail(pack(d), pytrace=False)


def test_year_2020():
    show({"y": 2020, "base": [x.tolist() for x in results(2020)]})


def test_year_2021():
    show({"y": 2021, "base": [x.tolist() for x in results(2021)]})


def test_states_2020():
    base = results(2020)
    show({"y": 2020, "free": apart(base, results(2020, True))})


def test_states_2021():
    base = results(2021)
    show({"y": 2021, "free": apart(base, results(2021, True, 12)),
          "floor_uplift": apart(base, results(2021, False, 12)), "floor": apart(base, results(2021, False, 0))})


def test_other_years():
    import hashlib

    out = []
    for year in (2018, 2019, 2022, 2023, 2025):
        r = results(year)
        out.append(f"~~{year} " + " ".join(f"{hashlib.sha256(x.tobytes()).hexdigest()[:16]} {x.sum() / 100:.2f}" for x in r))
    import pytest

    pytest.fail("\n".join(out), pytrace=False)
