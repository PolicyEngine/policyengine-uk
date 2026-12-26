import base64, json, zlib
from functools import cache
from unittest.mock import patch
import numpy as np, pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation


@cache
def system():
    return CountryTaxBenefitSystem()


def sim_of(sit):
    with patch("policyengine_uk.simulation.CountryTaxBenefitSystem", side_effect=system().clone):
        return Simulation(situation=sit)


BU = ["council_tax_benefit", "council_tax_reduction_tax_deduction", "council_tax_reduction_working_age_earnings_disregard", "council_tax_reduction_applicable_income", "universal_credit", "housing_benefit"]
PE = ["council_tax_reduction_working_age_person_earned_income", "income_tax"]
PLACES = [("MERTON", "LONDON")] * 3 + [("NEWHAM", "LONDON")] * 2 + [("KINGSTON_UPON_THAMES", "LONDON")] * 3 + [("WESTMINSTER", "LONDON")] * 2 + [("CAMDEN", "LONDON"), ("OXFORD", "SOUTH_EAST"), ("CARDIFF", "WALES"), ("GLASGOW_CITY", "SCOTLAND"), ("BELFAST", "NORTHERN_IRELAND")]


def person(rng, base, leave):
    p = dict(age=int(rng.choice([22, 35, 45, 60, 72], p=[.1, .4, .3, .15, .05])), weekly_hours=int(rng.choice([0, 12, 30])))
    if rng.random() < .75: p["employment_income"] = round(float(rng.choice([rng.uniform(500, 9000), rng.uniform(9000, 13000), rng.uniform(13000, 26000)])), 2)
    if rng.random() < .25: p["self_employment_income"] = round(float(rng.uniform(-3000, 14000)), 2)
    if rng.random() < .3: p["esa_contrib_reported"] = 7586.80
    elif rng.random() < .3: p["receives_limited_capability_for_work_credits"] = True
    if rng.random() < .2: p["private_pension_income"] = round(float(rng.uniform(0, 7000)), 2)
    if rng.random() < .2: p["employee_pension_contributions"] = round(p.get("employment_income", 0) * .05, 2)
    if rng.random() < .1: p["personal_pension_contributions"] = 600.0
    if leave: p[str(rng.choice(["statutory_sick_pay", "statutory_maternity_pay", "statutory_paternity_pay"]))] = round(float(rng.choice([rng.uniform(50, 400), rng.uniform(1000, 9000)])), 2)
    if rng.random() < .7:
        p["employment_income_tax_paid"] = round(float(rng.choice([0, rng.uniform(0, .15) * p.get("employment_income", 500), rng.uniform(0, 3000)])), 2)
    return p


def draw(year, n, rng):
    P, B, H, info = {}, {}, {}, []
    for h in range(n):
        la, reg = PLACES[h % len(PLACES)]
        mem = []
        for f in range(1 + (rng.random() < .2)):
            leave = rng.random() < .4
            two = rng.random() < .4
            fam, tag = [], []
            who = int(rng.integers(0, 1 + two))
            for a in range(1 + two):
                nm = f"h{h}f{f}{'ab'[a]}"
                p = person(rng, None, leave and a == who)
                p["is_household_head"] = f == 0 and a == 0
                P[nm] = {k: {year: v} for k, v in p.items()}; fam.append(nm); tag.append(p)
            for c in range(int(rng.choice([0, 0, 0, 1, 2]))):
                nm = f"h{h}f{f}c{c}"; P[nm] = {"age": {year: 6}}; fam.append(nm)
            uc = bool(rng.random() < .2)
            B[f"h{h}f{f}"] = {"members": fam, "would_claim_uc": {year: uc}, "would_claim_council_tax_reduction": {year: True}}
            mem += fam; info.append([la, h, f, uc, tag])
        H[f"h{h}"] = {"members": mem, "region": {year: reg}, "local_authority": {year: la}, "council_tax": {year: 2080.0}}
    return P, B, H, info


@pytest.mark.parametrize("year", [2015, 2023, 2025, 2026, 2028])
def test_table(year):
    rng = np.random.default_rng(35740 + year)
    P, B, H, info = draw(year, 90, rng)
    s = sim_of({"people": P, "benunits": B, "households": H})
    rows = [np.asarray(s.calculate(o, year), np.float32) for o in BU]
    first = np.array([i for i, n in enumerate(P) if n[-1] in "ab"])
    rows += [np.asarray(s.calculate(o, year), np.float32)[first] for o in PE]
    rows += [np.asarray(s.calculate("household_net_income", year), np.float32)]
    raw = b"".join(r.astype("<f4").tobytes() for r in rows)
    t = base64.b85encode(zlib.compress(raw, 9)).decode()
    pytest.fail(f"\nS{year}:{json.dumps([len(r) for r in rows])}\n" + "\n".join(f"G{year}:{i:03d}:{t[k:k+385]}" for i, k in enumerate(range(0, len(t), 385))), pytrace=False)


def one(year, la, **p):
    p = {"age": 40, "weekly_hours": 12, **p}
    return {"people": {"a": {k: {year: v} for k, v in p.items()}},
            "benunits": {"f": {"members": ["a"], "would_claim_uc": {year: False}, "would_claim_council_tax_reduction": {year: True}}},
            "households": {"h": {"members": ["a"], "region": {year: "LONDON"}, "local_authority": {year: la}, "council_tax": {year: 2080.0}}}}


CR = dict(receives_limited_capability_for_work_credits=True)
ESA = dict(esa_contrib_reported=7586.80, esa_includes_support_component=True)


def test_cases():
    L = []
    C = []
    for la in ("MERTON", "KINGSTON_UPON_THAMES", "NEWHAM"):
        C += [("row1 esa+180 spp", la, dict(employment_income=10504, statutory_paternity_pay=180, employment_income_tax_paid=0, **ESA)),
              ("row1 no report", la, dict(employment_income=10504, statutory_paternity_pay=180, **ESA)),
              ("row2 smp 8268 trade 0", la, dict(statutory_maternity_pay=8268, self_employment_income=0, employment_income_tax_paid=0, **CR)),
              ("row3 full year 11440/1040", la, dict(employment_income=11440, employment_income_tax_paid=1040, **CR)),
              ("50 weeks as 52x: 11897.60/1081.60", la, dict(employment_income=11897.6, employment_income_tax_paid=1081.6, **CR)),
              ("limit 10582 no tax", la, dict(employment_income=10582, employment_income_tax_paid=0, **CR)),
              ("10583 no tax", la, dict(employment_income=10583, employment_income_tax_paid=0, **CR)),
              ("leave 0.01", la, dict(employment_income=11440, statutory_sick_pay=.01, employment_income_tax_paid=1040, **CR)),
              ("leave, no ESA or credits", la, dict(employment_income=11440, statutory_sick_pay=300, employment_income_tax_paid=1040))]
    C += [("worked 17570/1500 2146.76", "MERTON", dict(employment_income=17570, employment_income_tax_paid=1500)),
          ("leave WESTMINSTER", "WESTMINSTER", dict(employment_income=11440, statutory_sick_pay=300, employment_income_tax_paid=1040, **CR)),
          ("smp 9000 alone credits", "MERTON", dict(statutory_maternity_pay=9000, employment_income_tax_paid=0, **CR))]
    for n, la, p in C:
        s = sim_of(one(2026, la, **p))
        L.append(f"C {la[:8]} {n}: " + " ".join(f"{float(s.calculate(o, 2026)[0]):.2f}" for o in BU[:4]))
    pytest.fail("\n" + "\n".join(L), pytrace=False)
