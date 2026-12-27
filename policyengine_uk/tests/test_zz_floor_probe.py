"""Throwaway: made-up homes, printed packed."""
import base64, json, random, sys, zlib


def homes():
    r = random.Random(3628)
    out = []

    def fixed(area, profit, tax, **k):
        h = dict(area=area, tax=tax, rent=0, savings=0, claim=True, nondep=None, kids=[],
                 people=[dict(age=40, hours=1820, trade=profit)])
        h.update(k)
        out.append(h)

    C = ["MERTON", "NEWHAM", "WESTMINSTER", "KINGSTON_UPON_THAMES"]
    for a in ["WALES"] + C + ["SCOTLAND", "OXFORD", "LEEDS"]:
        fixed(a, 2400, 1500)
        fixed(a, 2000, 1400)
        fixed(a, 9000, 1500, rent=6000)
    old = dict(age=70, hours=0, trade=0)
    for a in ["WALES", "MERTON", "SCOTLAND", "LEEDS"]:
        fixed(a, 2400, 1500, people=[dict(age=60, hours=1820, trade=2400), old])
    n = len(out)
    plan = [("WALES", 600)] + [(c, 75) for c in C] + [("SCOTLAND", 80), ("OXFORD", 40)]
    for area, count in plan:
        for i in range(count):
            trader = i % 2 == 0
            shape = r.choices(["single", "couple", "lone", "family"], [45, 20, 15, 20])[0]
            adults = 2 if shape in ("couple", "family") else 1
            people = []
            for j in range(adults):
                p = dict(age=r.randint(19, 63), hours=52 * r.choice([10, 16, 24, 30, 35, 37, 45]), trade=0)
                if j == 0 and trader:
                    p["trade"] = r.choice([r.randint(100, 500), 500, r.randint(500, 5000), r.randint(3000, 14000), r.randint(10000, 24000)])
                    if r.random() < 0.1:
                        p["pay"] = r.randint(500, 6000)
                    if r.random() < 0.06:
                        p["startup"] = True
                elif j == 1 and trader and r.random() < 0.3:
                    p["trade"] = r.randint(500, 12000)
                elif r.random() < (0.7 if j == 0 else 0.45):
                    p["pay"] = r.randint(1000, 26000)
                else:
                    p["hours"] = 0
                if r.random() < 0.08:
                    p["pension"] = r.randint(300, 4000)
                if r.random() < 0.06:
                    p["pip"] = True
                people.append(p)
            if adults == 2:
                people[1]["age"] = min(63, max(19, people[0]["age"] + r.randint(-9, 9)))
            if adults == 2 and r.random() < 0.15:
                people[0]["age"] = r.randint(52, 63)
                people[1].update(age=r.randint(67, 71), hours=0, trade=0)
                people[1].pop("pay", None)
            kids = [r.randint(0, 15) for _ in range(r.choice([1, 1, 2, 3]))] if shape in ("lone", "family") else []
            out.append(dict(
                area=area, tax=r.randint(700, 2900), rent=r.choice([0, 0, 52 * r.randint(50, 130), 52 * r.randint(60, 200)]),
                savings=r.choice([0, 0, 0, 0, r.randint(500, 5900), r.randint(6000, 15900), 15999, 17000]),
                claim=r.random() < 0.9, nondep=r.choice([None] * 7 + [r.randint(2000, 25000)]), kids=kids, people=people))
    return n, out


def situation(year):
    _, hs = homes()
    P, B, H = {}, {}, {}
    for n, h in enumerate(hs):
        main = []
        for j, a in enumerate(h["people"]):
            k = f"p{n}_{j}"
            main.append(k)
            P[k] = {"age": {year: a["age"]}, "hours_worked": {year: a["hours"]}, "self_employment_income": {year: a["trade"]},
                    "employment_income": {year: a.get("pay", 0)}, "private_pension_income": {year: a.get("pension", 0)},
                    "uc_is_in_startup_period": {year: a.get("startup", False)}}
            if a.get("pip"):
                P[k]["pip_dl_category"] = {year: "STANDARD"}
        for j, age in enumerate(h["kids"]):
            k = f"c{n}_{j}"
            main.append(k)
            P[k] = {"age": {year: age}}
        B[f"b{n}"] = {"members": list(main), "would_claim_uc": {year: h["claim"]}}
        if h["nondep"]:
            P[f"n{n}"] = {"age": {year: max(18, min(30, max(a["age"] for a in h["people"]) - 1))}, "hours_worked": {year: 1820}, "employment_income": {year: h["nondep"]}}
            B[f"nb{n}"] = {"members": [f"n{n}"], "would_claim_uc": {year: False}}
            main.append(f"n{n}")
        a = h["area"]
        region = a if a in ("WALES", "SCOTLAND") else {"OXFORD": "SOUTH_EAST", "LEEDS": "YORKSHIRE"}.get(a, "LONDON")
        H[f"h{n}"] = {"members": main, "region": {year: region}, "council_tax": {year: h["tax"]}, "rent": {year: h["rent"]},
                      "savings": {year: h["savings"]}, "tenure_type": {year: "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT"}}
        if a not in ("WALES", "SCOTLAND"):
            H[f"h{n}"]["local_authority"] = {year: a}
    return {"people": P, "benunits": B, "households": H}


def pack(d):
    s = base64.b85encode(zlib.compress(json.dumps(d, separators=(",", ":")).encode(), 9)).decode()
    return "packed\n" + "\n".join("~" + s[i:i + 380] for i in range(0, len(s), 380))


def run(year):
    import numpy as np
    import pytest
    from policyengine_uk import Simulation

    sit = situation(year)
    sim = Simulation(situation=sit)
    first = np.array([i for i, b in enumerate(sit["benunits"]) if b[0] == "b"])
    pence = lambda x: [int(v) for v in np.rint(np.asarray(x, dtype=float) * 100)]
    bu = lambda s, v: np.asarray(s.calculate(v, year), dtype=float)[first]
    d = {"ctr": pence(bu(sim, "council_tax_benefit")), "uc": pence(bu(sim, "universal_credit"))}
    ids = np.asarray(sim.populations["benunit"].members_entity_id)
    who = np.asarray(sim.calculate("is_uc_assessed_claimant", year), dtype=bool)

    def total(v):
        x = np.asarray(sim.calculate(v, year), dtype=float) * who
        return np.bincount(ids, weights=x)[first]

    floor, actual = total("uc_individual_earned_income"), total("uc_individual_earned_income_before_mif")
    bound = [int(i) for i in np.flatnonzero(floor > actual + 0.005)]
    d["bound"] = bound
    import os
    if os.path.exists("policyengine_uk/tests/zz_components"):
        other = situation(year)
        for k, b in other["benunits"].items():
            b["universal_credit"] = {year: 0}
            b["is_uc_entitled"] = {year: False}
        none = bu(Simulation(situation=other), "council_tax_benefit")
        nd = {"WALES": "council_tax_reduction_non_dep_deductions"}
        cols = dict(none=none, floor=floor, actual=actual, max=bu(sim, "uc_maximum_amount"), un=bu(sim, "uc_unearned_income"),
                    wa=bu(sim, "uc_work_allowance"), limit=np.minimum(bu(sim, "uc_benefit_cap"), 1e6), other=bu(sim, "uc_benefit_cap_welfare_benefits") - bu(sim, "universal_credit_pre_benefit_cap"),
                    nd=bu(sim, "council_tax_reduction_non_dep_deductions"),
                    ndl=sum(bu(sim, f"{c}_council_tax_reduction_non_dep_deductions") for c in ("merton", "newham", "westminster", "kingston_upon_thames")))
        for k, v in cols.items():
            p = pence(v)
            d[k] = [p[i] for i in bound]
    pytest.fail(pack(d), pytrace=False)


def test_2020():
    run(2020)


def test_2021():
    run(2021)
