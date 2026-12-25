"""Throwaway reader's test: prints tables and fails on purpose. Not for merging."""

import math

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SYS = CountryTaxBenefitSystem()
V = "housing_costs_minimum_guarantee_addition"
COST = "pension_credit_eligible_housing_costs"
W7 = {"age": 45, "weekly_hours": 35, "employment_income": 700 * 52}


def sim(ppl, bus, hhs, year, reform=None):
    w = lambda g: {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}
    return Simulation(situation={"people": w(ppl), "benunits": w(bus), "households": w(hhs)}, **({"reform": reform} if reform else {}))


def home(people, families, house=None, year=2026, **kw):
    """families: name -> (members, inputs)"""
    bus = {k: {"members": m, "claims_all_entitled_benefits": True, **x} for k, (m, x) in families.items()}
    h = {"h": {"members": list(people), "region": "NORTH_EAST", "tenure_type": "OWNED_OUTRIGHT", "council_tax": 1500.0, **(house or {})}}
    return sim(people, bus, h, year, **kw)


def show(name, s, year=2026):
    f = lambda v: np.round(np.asarray(s.calculate(v, year), float) / 52, 2).tolist()
    return (f"HOME {name}: addition {f(V)} PC {f('pension_credit')} GC {f('guarantee_credit')} HB {f('housing_benefit')} HBded {f('housing_benefit_non_dep_deductions')} "
            f"HBind {f('household_benefits_individual_non_dep_deduction')} inunit {s.calculate('is_benefit_unit_non_dependant_for_legacy_benefits', year).tolist()}")


OWNER = {"age": 70, "state_pension": 200 * 52, "is_household_head": True}
RENT = lambda r: {"rent": r * 52.0, "tenure_type": "RENT_FROM_HA"}


REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def scale(year):
    p = SYS.parameters(f"{year}-04-30").gov.dwp.housing_benefit.non_dep_deduction.amount
    return [float(t) for t in p.thresholds], [float(a) for a in p.amounts]


def drawn(year, n, seed):
    r = np.random.default_rng(seed * 1000 + year)
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    t, _ = scale(year)
    pay = [0] + [round(x, 2) * 52 for x in t[1:]] + [round(x, 2) * 52 - 1 for x in t[1:]] + [5200, 700 * 52]
    P, B, H = {}, {}, {}
    for h in range(n):
        names = []
        rent = float(pick(0, 0, 60, 130, 260)) * 52

        def adult(k):
            p = {"age": int(pick(17, 18, 21, 24, 25, 45, 58, 72)), "employment_income": float(pick(*pay)), "weekly_hours": float(pick(0, 15, 16, 35)), "self_employment_income": float(pick(0, 0, 0, -3000, 5000)), "savings_interest_income": float(pick(0, 0, 250))}
            if p["age"] == 72:
                p["state_pension"] = 52.0 * int(pick(0, 120, 230))
            if p["age"] < 25 and r.random() < 0.25:
                p["in_HE"] = True
            return p

        # owner's family: single or couple, perhaps with a grown-up child inside it
        mem = [f"h{h}o0"] + ([f"h{h}o1"] if r.random() < 0.4 else [])
        for i, k in enumerate(mem):
            P[k] = {"age": int(pick(68, 73, 85)), "state_pension": 52.0 * int(pick(100, 180, 230)), "is_claimant_or_partner": True, "is_household_head": i == 0}
            if r.random() < 0.05:
                P[k]["is_blind"] = True
        names += mem
        if r.random() < 0.3:
            k = f"h{h}oc"
            P[k] = {**adult(k), "is_claimant_or_partner": False}
            P[k]["age"] = max(20, min(58, P[k]["age"])); P[k].pop("state_pension", None)
            mem = mem + [k]; names.append(k)
        B[f"h{h}o"] = {"members": mem, "claims_all_entitled_benefits": True, COST: float(pick(20, 60.01, 150, 250)) * 52, "would_claim_housing_benefit": bool(r.random() < 0.7)}
        for f in range(int(pick(0, 1, 1, 2))):
            kind = pick("kin", "kin", "kin", "relrent", "lodger", "jointowner")
            mem = []
            for a in range(1 + int(r.random() < 0.4)):
                k = f"h{h}f{f}a{a}"
                P[k] = {**adult(k), "is_claimant_or_partner": True, "is_household_head": False}
                if kind == "jointowner":
                    P[k] = {"age": 70, "state_pension": 52.0 * int(pick(100, 230)), "is_claimant_or_partner": True, "is_household_head": False}
                if a:
                    P[k]["age"] = max(18, P[mem[0]]["age"]); 
                    if P[mem[0]]["age"] == 17: P[mem[0]]["age"] = 18
                if a == 0 and kind in ("relrent", "lodger"):
                    P[k]["rent_paid_as_lodger"] = 70 * 52.0
                    if kind == "relrent":
                        P[k]["householder_relationship"] = "CLOSE_RELATIVE"
                mem.append(k)
            if kind == "kin":
                for c in range(int(pick(0, 0, 1, 2))):
                    k = f"h{h}f{f}c{c}"
                    P[k] = {"age": int(r.integers(1, 15)), "is_claimant_or_partner": False}
                    mem.append(k)
            B[f"h{h}f{f}"] = {"members": mem, "claims_all_entitled_benefits": bool(kind == "jointowner" or r.random() < 0.7)}
            if kind == "jointowner":
                B[f"h{h}f{f}"][COST] = float(pick(10, 50.5, 150)) * 52
            names += mem
        H[f"h{h}"] = {"members": names, "region": str(pick(*REGIONS)), "tenure_type": "RENT_FROM_HA" if rent else "OWNED_OUTRIGHT", "rent": rent, "council_tax": 1500.0, "savings": float(pick(0, 0, 9000, 17000))}
    return P, B, H


OUT = ["household_net_income", "hbai_household_net_income", "gov_spending", "gov_tax", "pension_credit", "guarantee_credit", "savings_credit", "minimum_guarantee", "housing_benefit", "housing_benefit_non_dep_deductions", "council_tax_benefit", "universal_credit", "uc_non_dep_deductions", "winter_fuel_payment", "tv_licence", "child_benefit", "income_support", "working_tax_credit", "child_tax_credit", "income_tax"]
REF = {"none": None, "gc": {"gov.dwp.pension_credit.guarantee_credit.minimum_guarantee.SINGLE": {"2015-01-01.2035-12-31": 260}}, "age": {"gov.dwp.housing_benefit.non_dep_deduction.age_threshold": {"2015-01-01.2035-12-31": 25}}}


def test_default():
    import zlib
    rows = []
    for year in (2015, 2016, 2018, 2020, 2021, 2023, 2024, 2025, 2026, 2027, 2028, 2030):
        for rn, rf in REF.items():
            if rn != "none" and year not in (2016, 2026, 2030):
                continue
            P, B, H = drawn(year, 150, 3)
            B = {k: {a: b for a, b in v.items() if a != COST} for k, v in B.items()}
            s, cells = sim(P, B, H, year, reform=rf), []
            crc = 0
            for n in OUT:
                v = np.asarray(s.calculate(n, year), float)
                crc = zlib.crc32(np.round(v, 2).astype(np.float32).tobytes(), crc)
                cells.append(f"{v.sum():.2f}")
            rows.append(f"DEF {year} {rn} people {len(P)} {crc:08x} " + " ".join(cells))
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
