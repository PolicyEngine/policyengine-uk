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


def test_small():
    R = []
    c = {COST: 150 * 52.0}
    no = {"claims_all_entitled_benefits": False}
    one = lambda a, cost=150, house=None, own=None: home({"o": {**OWNER, **(own or {})}, "a": a}, {"o": (["o"], {COST: cost * 52.0}), "a": (["a"], no)}, house)
    for a in ({"age": 30, "current_education": "TERTIARY"}, {"age": 30, "current_education": "TERTIARY", "weekly_hours": 20, "employment_income": 300 * 52}, {"age": 18, "weekly_hours": 35, "employment_income": 700 * 52}):
        for r in (0, 200):
            R.append(show(f"STUDENT {a} rent {r}", one(a, house=RENT(r) if r else None)))
    for cap in (9000, 15000, 17000, 20000):
        R.append(show(f"CAPITAL {cap} income 230 rent 200 cost 60 son idle", one({"age": 45}, 60, {**RENT(200), "savings": float(cap)}, {"state_pension": 230 * 52})))
    R.append(show("JOINT TENANT friend 700, Scotland", home({"o": OWNER, "b": W7}, {"o": (["o"], {COST: 30 * 52.0}), "b": (["b"], {**no, "liable_for_share_of_household_rent": True})}, {**RENT(100), "region": "SCOTLAND"})))
    R.append(show("JOINT TENANT brother idle 60", home({"o": OWNER, "b": {"age": 60}}, {"o": (["o"], {COST: 30 * 52.0}), "b": (["b"], {**no, "liable_for_share_of_household_rent": True})}, RENT(100))))
    pytest.fail("\n" + "\n".join(R), pytrace=False)
