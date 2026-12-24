import numpy as np
import pytest
from policyengine_uk import Simulation

G = "uc_work_related_group"


def sim(families, year, reform=None):
    people, benunits, households = {}, {}, {}
    for i, (persons, b) in enumerate(families):
        names = []
        for j, person in enumerate(persons):
            n = f"p{i}_{j}"
            people[n] = {k: {year: v} for k, v in person.items()}
            names.append(n)
        benunits[f"b{i}"] = {"members": names, **{k: {year: v} for k, v in b.items()}}
        households[f"h{i}"] = {"members": names, "region": {year: ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"][i % 4]}}
    kw = {} if reform is None else {"reform": reform}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households}, **kw)


def test_show():
    out = []
    E = {"is_uc_entitled": True}

    def show(label, families, year, reform=None):
        s = sim(families, year, reform)
        out.append(f"{label} {year}: {[str(x) for x in s.calculate(G, year)]} A={s.calculate('uc_meets_administrative_earnings_threshold', year).astype(int).tolist()} E={s.calculate('uc_meets_earnings_threshold', year).astype(int).tolist()}")

    one = lambda pay, **k: ([{"age": 30, "employment_income": pay, **k}], E)
    two = lambda a, b: ([{"age": 30, "employment_income": a}, {"age": 30, "employment_income": b}], E)
    # the report's
    show("report couples", [two(6_000.36, 13_163.64), two(6_000, 13_164), two(6_000.12, 40_247.88), two(6_000, 40_248)], 2026)
    show("2015 4056/4061.19/4061.20", [one(4_056), one(4_061.19), one(4_061.20)], 2015)
    show("single limits", [one(p) for p in (-100, 0, 11_891.99, 11_892, 23_123.99, 23_124, 1e6)], 2026)
    # every split of the couple's limits in pence that a year's twelfths give
    rng = np.random.default_rng(0)
    for total, name in ((19_164, "admin"), (46_248, "individual")):
        firsts = np.round(rng.integers(1, 1_189_000 // 12, 250) * 12 / 100, 2)
        hit = sim([two(a, round(total - a, 2)) for a in firsts], 2026)
        miss = sim([two(a, round(total - a - 0.01, 2)) for a in firsts], 2026)
        var = "uc_meets_administrative_earnings_threshold" if name == "admin" else "uc_meets_earnings_threshold"
        out.append(f"{name}: at the limit {hit.calculate(var, 2026)[::2].mean()}, a penny below {miss.calculate(var, 2026)[::2].mean()}")
    for y in range(2015, 2031):
        show("year", [one(4_000), one(6_000), one(9_000), one(11_000), one(25_000), two(9_000, 0), two(9_000, 9_000)], y)
    show("self-employed/misc/no award", [([{"age": 30, "self_employment_income": 15_000}], E), ([{"age": 30, "miscellaneous_income": 15_000}], E), ([{"age": 30, "self_employment_income": -5_000, "employment_income": 15_000}], E), ([{"age": 30, "employment_income": 15_000}], {"is_uc_entitled": False})], 2026)
    base = "gov.dwp.universal_credit.work_requirements.administrative_earnings_threshold."
    show("reform 25h", [one(15_000), one(16_524)], 2026, {base + "hours.single": {"2026": 25}})
    show("baseline 25h", [one(15_000), one(16_524)], 2026)
    s = sim([([{"age": 30, "employment_income": 15_000}], {"would_claim_uc": True})], 2026)
    out.append("groups before earnings " + str([str(x) for x in s.calculate("uc_work_related_group_apart_from_earnings", 2026)]))
    pytest.fail("\n".join(out))
