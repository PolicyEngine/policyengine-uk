"""Throwaway comparison of drawn homes. Not for merging."""

import base64
import hashlib
import struct
import zlib
from random import Random

HOME = ["housing_benefit_applicable_income", "pension_credit_income", "income_support_applicable_income", "housing_benefit", "pension_credit", "council_tax_reduction", "council_tax_benefit", "universal_credit", "income_support", "household_net_income"]
EACH = ["personal_allowance", "income_tax", "makes_marriage_allowance_election", "pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions"]
PA = "gov.hmrc.income_tax.allowances.personal_allowance"
NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def draw(n=520, seed=3649):
    r = Random(seed)
    homes = []

    def adult(age):
        p = dict(age=age, is_claimant_or_partner=True, would_claim_marriage_allowance=r.random() < 0.8)
        if r.random() < 0.6:
            p["private_pension_income"] = r.choice([5000, 9540, 9600, 10600, 10630, 10660, 12000, r.randint(0, 28000)])
        if r.random() < 0.6:
            p["self_employment_income"] = r.choice([-2000, 0, 6000, 10600, 10630, 10660, 12000, r.randint(1, 22000), r.randint(1, 22000)])
        if r.random() < 0.2:
            p["employment_income"] = r.choice([3000, 10600, r.randint(1, 20000)])
        if r.random() < 0.15:
            p["property_income"] = r.choice([5000, 10600, r.randint(1, 15000)])
        if r.random() < 0.1:
            p["savings_interest_income"] = r.randint(1, 6000)
        if r.random() < 0.05:
            p["blind_persons_allowance"] = 2290
        return p

    for i in range(n):
        old = r.random() < 0.85
        a = r.randint(78, 92) if old else r.randint(66, 77)
        people = [[adult(a)]]
        couple = r.random() < 0.65
        if couple:
            people[0].append(adult(r.choice([r.randint(78, 90), r.randint(66, 77), r.randint(66, 76)])))
            if r.random() < 0.5:
                people[0].reverse()
        if r.random() < 0.2:
            people.append([adult(r.choice([30, 70, 84]))])
        homes.append(dict(nation=r.choice(NATIONS), fams=people, couple=couple, rent=r.choice([4000, 8000, 14000, 20000]), tax=r.choice([0, 1200])))
    # One trader of 81 about the end of the higher allowance.
    for total in (27690, 27700, 27810, 27819, 27820, 27830):
        for nation in ("ENGLAND", "SCOTLAND"):
            homes.append(dict(nation=nation, fams=[[dict(age=81, is_claimant_or_partner=True, self_employment_income=12000, private_pension_income=total - 12000)]], couple=False, rent=20000, tax=1200))
    for a, b in ((81, 80), (81, 72), (72, 81), (72, 70)):
        for giver in ("private_pension_income", "property_income"):
            for g in (5000, 10600, 10660):
                for nation in ("ENGLAND", "SCOTLAND"):
                    homes.append(dict(nation=nation, fams=[[dict(age=a, is_claimant_or_partner=True, would_claim_marriage_allowance=True, **{giver: g}), dict(age=b, is_claimant_or_partner=True, would_claim_marriage_allowance=True, self_employment_income=12000)]], couple=True, rent=10000, tax=1200))
    return homes


def situation(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = [f"p{i}_{f}_{j}" for j in range(len(fam))]
            for n, p in zip(m, fam):
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            s["people"][m[0]]["housing_benefit_reported"] = {year: 1}
            s["people"][m[0]]["council_tax_benefit_reported"] = {year: 1}
            every += m
            s["benunits"][f"b{i}_{f}"] = {"members": m, "is_married": {year: len(m) == 2}}
        s["households"][f"h{i}"] = {"members": every, "country": {year: h["nation"]}, "region": {year: "LONDON" if h["nation"] == "ENGLAND" else h["nation"]}, "tenure_type": {year: "RENT_FROM_COUNCIL"}, "rent": {year: h["rent"]}, "council_tax": {year: h["tax"]}}
    return s


def encode(cols):
    flat = [x for c in cols for x in c]
    raw = struct.pack(f"<{len(flat)}i", *flat)
    raw = b"".join(raw[k::4] for k in range(4))
    text = base64.b85encode(zlib.compress(raw, 9)).decode()
    lines = [text[k:k + 385] for k in range(0, len(text), 385)]
    return "\n".join([f"BEGIN {len(lines)}"] + [f"~{x}" for x in lines] + ["END"])


def results(year, reform=None, homes=None):
    from policyengine_uk import Simulation

    homes = homes or draw()
    sim = Simulation(situation=situation(homes, year), **({"reform": reform} if reform else {}))
    cols = []
    for name in HOME:
        if sim.tax_benefit_system.variables[name].entity.key == "benunit":
            cols.append([round(100 * float(x)) for x in sim.calculate(name, year)])
        else:
            cols.append([round(100 * float(x)) for x in sim.calculate(name, year, map_to="household")])
    for name in EACH:
        cols.append([round(100 * float(x)) for x in sim.calculate(name, year)])
    return cols


def digest(cols):
    return hashlib.md5(str(cols).encode()).hexdigest()[:8]


def test_2015():
    import pytest

    pytest.fail(encode(results(2015)), pytrace=False)


TABLE = ["housing_benefit_applicable_income", "pension_credit_income", "housing_benefit", "pension_credit", "household_net_income"]


def hand_homes():
    def one(nation="ENGLAND", age=81, **p):
        return dict(nation=nation, fams=[[dict(age=age, is_claimant_or_partner=True, **p)]], couple=False, rent=20000, tax=0)

    def two(a, b, nation="ENGLAND"):
        return dict(nation=nation, fams=[[dict(is_claimant_or_partner=True, would_claim_marriage_allowance=True, **x) for x in (a, b)]], couple=True, rent=14000, tax=0)

    T, P, R, B = "self_employment_income", "private_pension_income", "property_income", "blind_persons_allowance"
    homes = {}
    for total in (15000, 20000, 27690, 27810, 27819, 27820, 27821, 27830, 29000):
        homes[f"81 trade 12000 total {total}"] = one(**{T: 12000, P: total - 12000})
        homes[f"70 trade 12000 total {total}"] = one(age=70, **{T: 12000, P: total - 12000})
    homes["81 trade 1 pension 20000"] = one(**{T: 1, P: 20000})
    homes["81 trade 0 pension 20000"] = one(**{T: 0, P: 20000})
    for nation in ("ENGLAND", "SCOTLAND", "NORTHERN_IRELAND"):
        for age in (81, 70):
            homes[f"{nation} blind {age} trade 11000"] = one(nation, age, **{T: 11000, B: 2290})
            homes[f"{nation} blind {age} trade 12000 with partner"] = two({"age": age, T: 12000, B: 2290}, {"age": 69}, nation)
            homes[f"{nation} blind {age} trade 14000 with partner"] = two({"age": age, T: 14000, B: 2290}, {"age": 69}, nation)
    homes["MCA 83 trade 14000 with partner"] = two({"age": 83, T: 14000, "married_couples_allowance": 8355}, {"age": 80})
    homes["NI worst"] = dict(two({"age": 80, "employment_income": 7500, T: 12400, "dividend_income": 5300}, {"age": 72, R: 4500}, "NORTHERN_IRELAND"))
    homes["pc couple"] = two({"age": 81, R: 10600}, {"age": 80, T: 12000})
    homes["pc couple giver trades"] = two({"age": 81, T: 10630}, {"age": 72, T: 13000})
    homes["pc couple giver trades and rents"] = two({"age": 81, T: 5000, R: 5600}, {"age": 72, T: 13000})
    homes["pc couple giver pension trades"] = two({"age": 81, T: 5000, P: 5600}, {"age": 72, T: 13000})
    homes["pc couple younger giver"] = two({"age": 72, P: 9000}, {"age": 81, T: 13000})
    homes["loss and pension"] = two({"age": 81, T: -3000, P: 14000}, {"age": 80, T: 12000})
    return homes


def test_hand():
    import pytest

    homes = hand_homes()
    sim_cols = []
    from policyengine_uk import Simulation

    sim = Simulation(situation=situation(list(homes.values()), 2015))
    for name in TABLE:
        sim_cols.append([round(float(x), 2) for x in sim.calculate(name, 2015)])
    out = [f"{k}: " + " ".join(str(c[i]) for c in sim_cols) for i, k in enumerate(homes)]
    text = " ; ".join(out)
    pytest.fail("\n".join(["HAND " + " ".join(TABLE)] + ["=" + text[k:k + 380] for k in range(0, len(text), 380)]), pytrace=False)


