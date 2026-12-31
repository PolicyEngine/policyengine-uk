"""Where the time goes. Fails on purpose so that the tables are printed."""
import cProfile, io, pstats

import json, random, sys, time
from policyengine_uk import Simulation
Y = 2026
def homes(n, crossing, count):
    r = random.Random(3977); P, B, H = {}, {}, {}
    for i in range(n):
        m = []
        def add(**f):
            k = f"p{i}_{len(m)}"; m.append(k); P[k] = {a: {Y: b} for a, b in f.items()}
        add(age=r.randint(25, 60), employment_income=r.choice([0, 9000, 15000, 27000, 40000, 90000]))
        couple = r.random() < 0.5
        if couple: add(age=r.randint(25, 60), employment_income=r.choice([0, 12000, 30000]))
        for _ in range(r.choice([0, 0, 1, 2, 3])): add(age=r.choice([1, 3, 5, 8, 11, 14]))
        if i < crossing: add(age=16, current_education="UPPER_SECONDARY", childcare_expenses=6000)
        B[f"b{i}"] = {"members": m, "is_married": {Y: couple}, "would_claim_uc": {Y: True}}
        H[f"h{i}"] = {"members": m, "region": {Y: r.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"])}, "rent": {Y: 7000}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}}
    s = dict(people=P, benunits=B, households=H)
    if count > 1: s["axes"] = [[dict(name="savings_interest_income", min=0, max=900, count=count, period=Y)]]
    return s


def look(name, s, reform=None):
    text = [f"##### {name}"]
    for turn in range(2):
        sim = Simulation(situation=s, **({"reform": reform} if reform else {}))
        p = cProfile.Profile(time.process_time)
        p.enable()
        sim.calculate("household_net_income", Y)
        p.disable()
    for order in ("cumulative", "tottime"):
        b = io.StringIO()
        st = pstats.Stats(p, stream=b)
        st.sort_stats(order).print_stats("policyengine", 45 if order == "cumulative" else 16)
        text.append(b.getvalue().replace("/home/runner/work/policyengine-uk/policyengine-uk/", "").replace(".venv/lib/python3.13/site-packages/", ""))
    counts = {}
    for (f, line, fn), v in p.getstats() and pstats.Stats(p).stats.items():
        if fn in ("formula", "clone", "get_branch", "restrict", "_restrict", "_calculate", "calculate") or fn.startswith("formula_"):
            counts[fn] = counts.get(fn, 0) + v[1]
    text.append(str(sorted(counts.items(), key=lambda x: -x[1])[:12]))
    return "\n".join(text)


def test_where():
    rate = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2030-12-31": 0.21}}
    parts = [look("one family", homes(1, 1, 1)), look("ordinary", homes(1, 0, 1)), look("many", homes(400, 8, 50)), look("many, reform", homes(400, 8, 50), rate)]
    raise AssertionError("\n".join(parts))
