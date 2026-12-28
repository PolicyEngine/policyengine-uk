"""Throwaway: time, memory and depth on made-up homes of its own. usage: zz_cost.py KIND"""
import hashlib, json, resource, sys, time
from pathlib import Path

import numpy as np
import policyengine_uk
from policyengine_uk import Simulation

Y = 2026
W, S, G, Q, D = "employment_income", "self_employment_income", "gift_aid", "personal_pension_contributions", "dividend_income"
R = lambda r, c: dict(property_income=r, property_rental_income=r, property_finance_costs=c)
HOMES = [  # region, families: (people, married); the first adult of each home is its donor
    ("LONDON", [([{"age": 41, W: 13400, G: 700}, {"age": 39, W: 9000}, {"age": 4}], True)]),
    ("SCOTLAND", [([{"age": 52, W: 24000, G: 400, **R(4000, 2600)}, {"age": 50, W: 11000}], True)]),
    ("WALES", [([{"age": 75, "state_pension_reported": 9500, "private_pension_income": 3600, G: 900}, {"age": 72, "state_pension_reported": 6000}], True)]),
    ("NORTH_WEST", [([{"age": 29, S: 11000, G: 300}, {"age": 2}], False), ([{"age": 58, W: 31000}, {"age": 57, W: 4000}], True)]),
    ("NORTHERN_IRELAND", [([{"age": 47, W: 64000, D: 3000, G: 2500, "capital_gains_before_response": 9000}, {"age": 46, W: 12000}, {"age": 13}, {"age": 10}], True)]),
    ("SOUTH_EAST", [([{"age": 35, W: 12700, G: 1100, **R(1500, 900)}], False), ([{"age": 24, W: 19000}], False)]),
    ("LONDON", [([{"age": 68, "state_pension_reported": 11000, D: 8000, G: 1500}, {"age": 61, W: 15000}], True)]),
    ("EAST_MIDLANDS", [([{"age": 33, W: 21000}, {"age": 31, W: 10500}, {"age": 1}], True)]),
]


def build(kind, count, reform=None):
    P, B, H, i = {}, {}, {}, 0
    for h, (region, units) in enumerate(HOMES):
        members = []
        for u, (unit, married) in enumerate(units):
            ids = []
            for d in unit:
                f = dict(d)
                if kind == "few": f[G] = 0
                if kind == "savers" and f.get(G): f[Q] = 600
                P[f"p{i}"] = f; ids.append(f"p{i}"); i += 1
            B[f"b{h}_{u}"] = dict(members=ids, is_married={Y: married}, would_claim_uc={Y: True})
            members += ids
        H[f"h{h}"] = dict(members=members, region={Y: region}, rent={Y: 8000 if h % 2 else 0}, council_tax={Y: 1500}, tenure_type={Y: "RENT_PRIVATELY" if h % 2 else "OWNED_OUTRIGHT"})
    if kind == "few": P["p0"][G] = 0
    keys = {k for f in P.values() for k in f} | {G, Q, "savings_interest_income"}
    P = {n: {k: {Y: f.get(k, 0)} for k in keys} for n, f in P.items()}
    axis = dict(name=G, period=Y, index=0, min=0, max=3000, count=count) if kind == "few" else dict(name="savings_interest_income", period=Y, index=1, min=0, max=800, count=count)
    sit = dict(people=P, benunits=B, households=H)
    if count > 1: sit["axes"] = [[axis]]
    return Simulation(situation=sit, reform=reform), i


if __name__ == "__main__":
    kind = sys.argv[1]
    sys.setrecursionlimit(5000)
    if kind.startswith("deep"):
        _, reform, value = kind.split(":")
        rules = {"cut": {"gov.contrib.cec.state_pension_increase": -0.1}, "rate": {"gov.hmrc.income_tax.rates.uk[0].rate": {f"{Y}-01-01.{Y + 1}-12-31": 0.25}}}[reform]
        s, _ = build("savers", 1, rules)
        deepest = [0]
        real = Simulation._run_formula

        def run(self, *a):
            f, n = sys._getframe(), 0
            while f is not None: f, n = f.f_back, n + 1
            deepest[0] = max(deepest[0], n)
            return real(self, *a)
        Simulation._run_formula = run
        t = time.time()
        v = np.asarray(s.calculate(value, Y))
        print(f"depth {deepest[0]}|{hashlib.sha256(v.tobytes()).hexdigest()[:8]}|{time.time() - t:.0f}s")
        sys.exit()
    _, n = build(kind, 1)
    s, _ = build(kind, 31500 // n)
    made = [0]
    new = Simulation._new_branch

    def counted(self, name, **k):
        made[0] += 1
        return new(self, name, **k)
    Simulation._new_branch = counted
    gives = int((np.asarray(s.calculate(G, Y)) > 0).sum())
    t = time.time()
    v = [np.asarray(s.calculate(x, Y)) for x in ("gov_balance", "household_net_income")]
    t = time.time() - t
    charged = int((np.asarray(s.calculate("gift_aid_charge", Y)) > 0).sum()) if "gift_aid_charge" in s.tax_benefit_system.variables else 0
    print(f"{s.populations['person'].count} people, {gives} give, {charged} charged|{hashlib.sha256(b''.join(a.tobytes() for a in v)).hexdigest()[:8]}|{t:.1f}s|peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB|branches {made[0]}")
