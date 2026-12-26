"""Low-profit traders around 2020-21, and the first 2023 payment against a hand rule."""
import random
import numpy as np
import pytest
from policyengine_uk import Simulation

FACTS = ["uc_is_in_startup_period", "uc_is_adopter_in_first_year", "uc_is_responsible_foster_parent_of_child_under_one", "uc_is_in_pregnancy_or_post_confinement_period"]
ALL = FACTS + ["tax_free_childcare_self_employment_start_up_period", "tax_free_childcare_qualifying_temporary_absence"]
NAT = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def build(base, n, law_year=None, facts=FACTS, late=False):
    rng = random.Random(f"late {base} {n}")
    s = {"people": {}, "benunits": {}, "households": {}}
    for h in range(n):
        ads = rng.choice([1, 1, 2]); kids = rng.choice([0, 0, 1, 2]); um = []
        who = rng.randrange(ads)
        for a in range(ads):
            k = f"h{h}a{a}"
            p = {"age": {base: rng.choice([19, 24, 30, 45, 60])}}
            if rng.random() < .75 or a == who:
                prof = rng.choice([-1000, 0, 1, 4000, 8000, 12000])
                p.update({"self_employment_income": {base: prof}, "hours_worked": {base: rng.choice([1040, 1900])}, "employment_status": {base: "FT_SELF_EMPLOYED"}})
            if late and rng.random() < .5:
                x, y = rng.choice([(0, 40000), (40000, 0), (0, 0)])
                p["employment_income"] = {base: x, base + 1: y}
            f = rng.choice(facts)
            for q in facts:
                p[q] = {base: a == who and q == f}
                if law_year and q == "uc_is_in_startup_period":
                    p[q][law_year] = True
            s["people"][k] = p; um.append(k)
        for c in range(kids):
            s["people"][f"h{h}c{c}"] = {"age": {base: rng.choice([1, 4, 9])}}; um.append(f"h{h}c{c}")
        s["benunits"][f"h{h}"] = {"members": um, "would_claim_uc": {base: True}, "benunit_reported_capital": {base: rng.choice([0, 0, 16000, 16001])}}
        s["households"][f"h{h}"] = {"members": um, "region": {base: NAT[h % 4]}, "rent": {base: rng.choice([0, 6000, 12000])}, "council_tax": {base: 1500}}
    return Simulation(situation=s)


def test_suspension():
    out = []
    for base in (2018, 2019):
        a, law = build(base, 80), build(base, 80, law_year=2020)
        for v in ("universal_credit", "household_net_income"):
            x, y = (np.asarray(m.calculate(v, 2020, map_to="household"), float) for m in (a, law))
            bad = abs(x - y) > .05
            out.append(f"{base} {v}: homes away from no-floor result in 2020-21 {int(bad.sum())} of 80, diff {(x - y).min():.2f}..{(x - y).max():.2f}")
            if v == "universal_credit":
                out.append("  by nation " + ",".join(str(int(bad[i::4].sum())) for i in range(4)))
    pytest.fail("\n".join(out), pytrace=False)


def test_payment():
    out = []
    s = build(2022, 160, facts=ALL, late=True)
    col = s.calculate("cost_of_living_means_tested_payment", 2023)
    q = [np.asarray(s.calculate("universal_credit", y)) > 0 for y in (2022, 2023)]
    tc = [np.asarray(s.calculate("working_tax_credit", y)) + np.asarray(s.calculate("child_tax_credit", y)) > 0 for y in (2022, 2023)]
    pc = [np.asarray(s.calculate("pension_credit", y)) > 0 for y in (2022, 2023)]
    r = 301 * (q[0] | tc[0] | pc[0]) + 599 * (q[1] | tc[1] | pc[1])
    out.append(f"payment: homes off the hand rule {int((abs(np.asarray(col) - r) > .05).sum())} of 160; sums {np.asarray(col).sum():.0f} {r.sum():.0f}; counts " + str({int(k): int((np.asarray(col) == k).sum()) for k in set(np.asarray(col))}))
    pytest.fail("\n".join(out), pytrace=False)
