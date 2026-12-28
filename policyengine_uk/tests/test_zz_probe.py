import collections
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

@pytest.mark.parametrize("year", [2018, 2020, 2022, 2023, 2024, 2025, 2026, 2028])
def test_probe(year):
    r = np.random.default_rng(3817 + year); n = 1500
    rate = system.parameters(f"{year}-04-30").gov.dwp.carers_allowance.rate
    P, B, H, kind = {}, {}, {}, []
    at = lambda d: {k: {year: v} for k, v in d.items()}
    for i in range(n):
        entered = i % 3 == 0
        weeks = int(r.choice([52, 52, 1, 5, 12, 25, 26, 27, 40, 51]))
        ww = float(r.choice([0, 0, round(r.uniform(5, 160), 2)])) * weeks
        sp = float(r.choice([0, 0, round(r.uniform(1, 90), 2), 0.5])) * 52
        p = {"age": int(r.choice([30, 60, 70, 88, 89, 95])), "care_hours": 0 if entered else 40, "state_pension": sp, "war_widows_pension": ww, "war_widows_pension_weeks": weeks}
        k = "worked out"
        P[f"p{i}"] = (p, entered, sp, ww, weeks)
        B[f"b{i}"] = {"members": [f"p{i}"]}; H[f"h{i}"] = {"members": [f"p{i}"], **at({"country": "SCOTLAND"})}
    out = collections.Counter(); show = {}
    for flag in (False, True):   # an entry for one counts as an entry for all, so entered awards run apart
        names = [k for k, v in P.items() if v[1] == flag]; people = {}
        for k in names:
            p, _, sp, ww, weeks = P[k]; p = dict(p)
            if flag:
                w = int(r.choice([52, 52, 52, 40, 27, 26, 10])); full = max(rate - sp / 52, 0) * (52 - (weeks if ww else 0)) + max(rate - sp / 52 - ww / max(weeks, 1), 0) * (weeks if ww else 0)
                a = round(max(full * w / 52 + float(r.choice([0, 0, 0.01, -0.01, -0.26, 0.26, -0.01 * full])), 0), 2)
                csp = year >= 2024 and r.random() < 0.5 and year < 2026
                p.update(carers_allowance=0 if csp else a, carer_support_payment=a if csp else 0)
            people[k] = at(p)
        sim = Simulation(situation={"people": people, "benunits": {k.replace("p", "b"): B[k.replace("p", "b")] for k in names}, "households": {k.replace("p", "h"): H[k.replace("p", "h")] for k in names}})
        c = lambda v: np.asarray(sim.calculate(v, year), dtype=np.float32)
        ca, cs, new = c("carers_allowance"), c("carer_support_payment"), c("carers_allowance_supplement")
        full = np.float32(52 * rate); H52 = 52 * 0.005
        def whole(paid, over): left = full - over; return (paid > 0) & (np.abs(paid - left) <= np.maximum(H52, 0.01 * left))
        oa, oc = c("carers_allowance_overlapping_benefits"), c("carer_support_payment_overlapping_benefits")
        april = whole(ca, oa); paid = ca
        if year in (2024, 2025): paid = ca + cs; april = april | whole(cs, oc) | whole(paid, oc)
        april = april | (paid > 0.99 * full); october = april | (paid - 26 * rate > 0.005)
        if year >= 2026: april, october = april & ~(cs > 0), october & ~(cs > 0)
        am = lambda m: system.parameters(f"{year}-{m:02d}-01").gov.social_security_scotland.carers_allowance_supplement.amount
        old = april * am(4) + october * am(10)
        for j, k in enumerate(names):
            p, _, sp, ww, weeks = P[k]
            d = round(float(new[j] - old[j]), 2); wk = "all year or none" if not ww or weeks == 52 else "part of the year, up to 25 weeks" if weeks < 26 else "part of the year, 26 weeks or more"
            key = ("entered" if flag else "worked out", wk, "age 88 or less" if p["age"] <= 88 and year >= 2026 else "", "up" if d > 0 else "down" if d < 0 else "same"); out[key] += 1
            if d and len(show.setdefault(key, [])) < 2: show[key].append((p["age"], sp, ww, weeks, round(float(ca[j]), 2), round(float(cs[j]), 2), "main", round(float(old[j]), 2), "new", round(float(new[j]), 2)))
    for k, v in sorted(out.items()):
        if k[0] == "worked out" or k[3] != "same":
            print(f"Error: PROBE {year} {v} {k[0]}, {k[1]}, {k[2]}, {k[3]} {show.get(k, [''])[0]}")
    raise AssertionError("PROBE")
