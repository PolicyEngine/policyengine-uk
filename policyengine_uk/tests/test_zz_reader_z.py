import copy, hashlib, random
import numpy as np
import pytest
from policyengine_uk import Simulation

HH = ["property_purchased", "additional_residential_property_purchased", "non_residential_property_purchased"]
PP = ["lifetime_isa_withdrawals", "lifetime_isa_withdrawals_towards_first_home"]
OUT = ["stamp_duty_land_tax", "land_and_buildings_transaction_tax", "land_transaction_tax", "lifetime_isa_withdrawal_charge", "household_tax", "gov_tax", "household_net_income", "universal_credit", "council_tax_reduction"]
PRICES = [0, -5000, 39999.99, 40000, 125000, 125000.01, 145000, 180000, 225000, 250000, 300000, 425000, 500000, 625000.01, 925000, 1500000, 2300000]


def make(rng, y, n, mode):
    P, B, H = {}, {}, {}
    def when(v, nil):
        if mode == "once":
            return {y: v}
        if mode == "zeros":
            return {y: v, y + 1: nil, y + 2: nil}
        if mode == "two years":
            return {f"year:{y}:2": v}
        if mode == "two years by hand":
            return {y: v, y + 1: v, y + 2: nil}
    for i in range(n):
        m = []
        for f in range(rng.choice([1, 1, 2])):
            g = []
            for a in range(rng.choice([1, 2])):
                k = f"p{i}_{f}_{a}"
                w = rng.choice([0, 0, 1000, 4000, 10000, -50])
                P[k] = {"age": {y: rng.choice([22, 35, 48, 57, 58, 59, 60, 70])},
                        "employment_income": {y: rng.choice([0, 9000, 25000, 60000])},
                        "self_employment_income": {y: rng.choice([0, 0, -4000])},
                        "lifetime_isa_first_time_buyer": {y: rng.random() < 0.6},
                        "lifetime_isa_months_since_first_payment": {y: rng.choice([3, 24])},
                        PP[0]: when(w, 0), PP[1]: when(rng.choice([0, w, w / 2]), 0)}
                g.append(k)
            if rng.random() < 0.4:
                k = f"p{i}_{f}_c"; P[k] = {"age": {y: 5}}; g.append(k)
            B[f"b{i}_{f}"] = {"members": g, "would_claim_uc": {y: True}}
            m += g
        h = {"members": m, "region": {y: rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"])},
             "council_tax": {y: 1500},
             "main_residence_value": {y: rng.choice(PRICES)},
             "main_residential_property_purchased_is_first_home": {y: rng.random() < 0.5},
             "main_residential_property_purchased_with_mortgage": {y: True},
             "main_residential_property_purchased_is_in_uk": {y: True},
             HH[0]: when(rng.random() < 0.5, False),
             HH[1]: when(rng.choice([0, 0] + PRICES), 0),
             HH[2]: when(rng.choice([0, 0] + PRICES), 0)}
        H[f"h{i}"] = h
    return {"people": P, "benunits": B, "households": H}


def values(sim, year):
    r = []
    for v in OUT:
        try:
            r.append(np.round(np.asarray(sim.calculate(v, year), float), 2))
        except Exception as x:
            r.append(np.array([-777.0]))
    return r


def test_drawn():
    L = []
    tally = {}
    for y in range(2015, 2030):
        for a, b in (("once", "zeros"), ("two years", "two years by hand")):
            s = Simulation(situation=make(random.Random(y), y, 40, a))
            t = Simulation(situation=make(random.Random(y), y, 40, b))
            order = (y, y + 1, y + 2) if y % 2 else (y + 2, y, y + 1)
            S = {q: values(s, q) for q in order}
            T = {q: values(t, q) for q in order}
            for q in (y, y + 1, y + 2):
                for name, one, two in zip(OUT, S[q], T[q]):
                    d = one - two
                    k = tally.setdefault((a, q - y, name), [0, 0, 0.0, 0.0])
                    k[0] += len(d); k[1] += int((abs(d) > 0.011).sum()); k[2] = min(k[2], float(d.min())); k[3] = max(k[3], float(d.max()))
            if a == "once":
                L.append(f"ZH {y} " + " ".join(f"{n[:14]}:{hashlib.sha256(np.round(v, 1).tobytes()).hexdigest()[:6]}:{v.sum():.0f}" for n, v in zip(OUT, S[y])))
    for k, v in tally.items():
        if v[1] or k[2] in OUT[:4]:
            L.append(f"ZT {k}: compared {v[0]} differ from entries made by hand {v[1]} from {v[2]:.2f} to {v[3]:.2f}")
    pytest.fail("\n".join(L), pytrace=False)


def one(person=None, home=None, second=None):
    P = {"a": {"age": {2026: 35}, **(person or {})}}
    H = {"h": {"members": ["a"], "region": {2026: "LONDON"}, **(home or {})}}
    B = {"b": {"members": ["a"]}}
    if second is not None:
        P["z"] = {"age": {2026: 35}, **second}; H["i"] = {"members": ["z"], "region": {2026: "LONDON"}}; B["c"] = {"members": ["z"]}
    return {"people": P, "benunits": B, "households": H}


def test_cases():
    L = []
    def show(tag, sit, years=(2025, 2026, 2027, 2028), var="lifetime_isa_withdrawal_charge", f=lambda s: s, **kw):
        try:
            s = f(Simulation(situation=sit, **kw))
            L.append(f"ZS {tag}: " + " ".join(f"{y}={[round(float(x), 2) for x in s.calculate(var, y)]}" for y in years))
        except Exception as x:
            L.append(f"ZS {tag}: {type(x).__name__} {str(x)[:230]}")
    W, F = PP
    show("4,000 out in 2026", one({W: {2026: 4000}}))
    show("same, clone", one({W: {2026: 4000}}), f=lambda s: s.clone())
    show("same, branch", one({W: {2026: 4000}}), f=lambda s: s.get_branch("q"))
    show("no year given", one({W: 4000}))
    show("year:2026:2", one({W: {"year:2026:2": 4000}}))
    show("month 2026-01", one({W: {"2026-01": 4000}}))
    show("month:2026-01:12", one({W: {"month:2026-01:12": 4000}}))
    show("month:2026-01:18", one({W: {"month:2026-01:18": 4000}}))
    show("month:2026-04:12", one({W: {"month:2026-04:12": 4000}}))
    show("2026-06", one({W: {"2026-06": 4000}}))
    show("year:2026-04-06", one({W: {"year:2026-04-06": 4000}}))
    show("towards home 2026-06", one({W: {2026: 4000}, F: {"2026-06": 4000}}))
    show("None", one({W: {2026: 4000, "2026-06": None}}))
    show("2025 mine, 2026 other", one({W: {2025: 4000}}, second={W: {2026: 8000}}))
    show("2026 mine, 2027 other", one({W: {2026: 4000}}, second={W: {2027: 8000}}))
    show("reform", one({W: {2026: 4000}}), reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13000})
    show("baseline", one({W: {2026: 4000}}), reform={"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13000}, f=lambda s: s.baseline)
    ax = one(); ax["axes"] = [[{"name": W, "count": 3, "min": 0, "max": 8000, "period": 2026}]]
    show("axis", ax)
    ax = one(); ax["axes"] = [[{"name": W, "count": 3, "min": 0, "max": 8000, "period": "2026-06"}]]
    show("axis June", ax)
    ax = one(); ax["axes"] = [[{"name": W, "count": 3, "min": 0, "max": 8000}]]
    show("axis no period", ax)
    def edit(p):
        def g(s):
            s.calculate("household_net_income", 2027)
            s.set_input(W, p, np.array([4000.0]))
            return s
        return g
    for p in (2026, "2026-06", "2026-01-15", "year:2026-01-15", "year:2027:2"):
        show(f"edit after reading {p}", one(), f=edit(p))
    house = {"property_purchased": {2026: True}, "main_residence_value": {2026: 300000}, HH[1]: {2026: 200000}}
    show("tax on homes 2026", one(home=house), var="stamp_duty_land_tax")
    show("net", one({W: {2026: 4000}, "employment_income": {2026: 30000}}, house), var="household_net_income")
    show("situation as flat", {"people": {"a": {"age": 35, W: 4000}}}, )
    s = Simulation(situation=one({W: {2026: 4000}}))
    L.append("ZS input again: " + str([s.calculate(W, y).tolist() for y in (2026, 2027)]) + " plain input " + str(all(s.tax_benefit_system.variables[v].is_input_variable() for v in HH + PP)))
    pytest.fail("\n".join(L), pytrace=False)
