"""Throwaway reader tables. Not for merging."""
import hashlib
import importlib.util
from collections import Counter
from pathlib import Path
from random import Random
import numpy as np
import pytest
from policyengine_uk import Simulation

spec = importlib.util.spec_from_file_location("zz_reader_tools", Path(__file__).with_name("zz_reader_tools.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
ELEMENT = T.ELEMENT


def draw(r):
    kind = r.choice(["old", "mixed", "work", "work", "work"])
    if kind == "old":
        ages = (r.choice([67, 70, 80]), r.choice([67, 72]))
    elif kind == "mixed":
        ages = (r.choice([67, 70, 75]), r.choice([40, 55, 60, 64]))
    else:
        y = r.choice([19, 24, 35, 50, 60])
        ages = (y + r.choice([0, 0, 0, 1, 3, 5]), y)
    couple = []
    for age in ages:
        p = dict(age=age, care_hours=r.choice([35, 35, 35, 35, 35, 20]), would_claim_carers_allowance=r.random() < 0.85,
                 is_disabled_for_benefits=r.random() < 0.4,
                 employment_income_before_lsr=r.choice([0, 0, 0, 0, 3000, 5400, 9000, 10590, 24000]) if age < 67 else 0,
                 self_employment_income=r.choice([0, 0, 0, 0, 0, 4000, -1500]) if age < 67 else 0,
                 private_pension_income=r.choice([0, 0, 0, 3000, 18000]) if age >= 58 else 0,
                 state_pension=r.choice([2000, 9000, 11500]) if age >= 67 else 0,
                 esa_contrib=r.choice([0, 0, 0, 4500, 7000]) if age < 66 else 0,
                 qualifies_for_apprentice_minimum_wage=age < 25 and r.random() < 0.4,
                 carers_allowance_reported=r.choice([0] * 9 + [2000]), savings_interest_income=r.choice([0, 0, 0, 50]))
        p["esa_includes_support_component"] = r.random() < 0.7
        p["hours_worked"] = r.choice([300, 700, 1200]) if p["employment_income_before_lsr"] or p["self_employment_income"] else 0
        couple.append(p)
    kids = [dict(age=9, dla_sc_category="HIGHER")] if r.random() < 0.4 else []
    if r.random() < 0.35 and min(ages) < 60:
        kids.append(dict(age=r.choice([1, 3, 4])))
    return dict(couple=couple, kids=kids, head=r.random() < 0.5, claims=r.random() < 0.7, other=r.choice([0, 0, 0, 20000]),
                region=r.choice(["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]), rent=r.choice([0, 5000, 9000]))


BASE = dict(care_hours=0, would_claim_carers_allowance=False, is_disabled_for_benefits=False, employment_income_before_lsr=0, self_employment_income=0, hours_worked=0, private_pension_income=0, state_pension=0, esa_contrib=0, qualifies_for_apprentice_minimum_wage=False, dla_sc_category="NONE", carers_allowance_reported=0, esa_includes_support_component=True, savings_interest_income=0)


def build(homes, year, group):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        for rev in (0, 1):
            t = f"{i}_{rev}"
            people = [(f"a{t}", h["couple"][0]), (f"b{t}", h["couple"][1])] + [(f"k{n}_{t}", k) for n, k in enumerate(h["kids"])]
            for j, (name, facts) in enumerate(people):
                facts = {**BASE, **facts, "is_claimant_or_partner": j < 2}
                if group:
                    facts["is_benunit_head"] = j == (0 if h["head"] else 1)
                people[j] = (name, facts)
            if rev:
                people = people[::-1]
            for name, facts in people:
                s["people"][name] = {k: {year: v} for k, v in facts.items()}
            ids = [n for n, _ in people]
            s["benunits"][f"u{t}"] = {"members": ids, "would_claim_uc": {year: h["claims"]}}
            every = list(ids)
            if h["other"]:
                o = f"o{t}"
                facts = {**BASE, "age": 45, "employment_income_before_lsr": h["other"], "is_claimant_or_partner": True}
                if group:
                    facts["is_benunit_head"] = True
                s["people"][o] = {k: {year: v} for k, v in facts.items()}
                s["benunits"][f"v{t}"] = {"members": [o]}
                every.append(o)
            s["households"][f"h{t}"] = {"members": every, "region": {year: h["region"]}, "rent": {year: h["rent"]}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}
    return s


HOME = ["household_net_income", "extended_childcare_entitlement", "household_tax", "universal_credit"]
PERSON = ["carers_allowance", "carer_support_payment", "is_entitled_to_carer_benefit", ELEMENT, "uc_limited_capability_for_WRA"]


def results(s, year, which):
    sim = Simulation(situation=s)
    with T.rules(sim, which):
        out = {}
        for v in HOME:
            a = np.asarray(sim.calculate(v, year, map_to="household"), dtype=float)
            assert len(a) == len(s["households"]), v
            out[v] = dict(zip(s["households"], a.round(2).tolist()))
        for v in PERSON:
            out[v] = dict(zip(s["people"], np.asarray(sim.calculate(v, year), dtype=float).round(2).tolist()))
    return out


HEAD = dict(age=60, is_disabled_for_benefits=True)
CASES = [
    # label, year, region, partner, head, home, kids: the last item varies private pension or pay
    ("A head 60 LCWRA; partner 70 SP 11,500 and a private pension", 2026, "NORTH_WEST", dict(age=70, state_pension=11_500), HEAD, {}, "private_pension_income", range(0, 6001, 1000)),
    ("B the same, partner 58, contributory ESA 7,000 and a private pension", 2026, "NORTH_WEST", dict(age=58, esa_contrib=7_000), HEAD, {}, "private_pension_income", range(0, 11001, 1500)),
    ("C as B, Northern Ireland 2024", 2024, "NORTHERN_IRELAND", dict(age=58, esa_contrib=6_500), HEAD, {}, "private_pension_income", range(0, 11001, 1500)),
    ("D as A, Wales 2019 (LCWRA element in the award)", 2019, "WALES", dict(age=64, esa_contrib=5_000), dict(age=55, is_disabled_for_benefits=True), {}, "private_pension_income", range(0, 11001, 1500)),
    ("E as A, council rent 6,000", 2026, "LONDON", dict(age=70, state_pension=11_500), HEAD, {"rent": 6_000, "tenure_type": "RENT_FROM_COUNCIL"}, "private_pension_income", range(6000, 13001, 1000)),
    ("F no head stated, elder 62 LCWRA, partner 60 contributory ESA 7,000 and pension", 2026, "NORTH_WEST", dict(age=60, esa_contrib=7_000), dict(age=62, is_disabled_for_benefits=True, nohead=1), {}, "private_pension_income", range(0, 11001, 1500)),
]


@pytest.mark.parametrize("which", range(len(CASES)))
def test_window(which):
    label, year, region, partner, head, home, name, values = CASES[which]
    head = dict(head)
    nohead = head.pop("nohead", 0)
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, v in enumerate(values):
        for n, f in ((f"e{i}", {**partner, name: v}), (f"y{i}", head)):
            f = {**BASE, **f, "care_hours": 35, "would_claim_carers_allowance": True, "is_claimant_or_partner": True}
            if not nohead:
                f["is_benunit_head"] = n[0] == "y"
            s["people"][n] = {k: {year: x} for k, x in f.items()}
        s["benunits"][f"u{i}"] = {"members": [f"e{i}", f"y{i}"], "would_claim_uc": {year: True}}
        s["households"][f"h{i}"] = {"members": [f"e{i}", f"y{i}"], "region": {year: region}, **{k: {year: x} for k, x in home.items()}}
    res = {m: results(s, year, m) for m in ("main", "here", "first", "last")}
    out = [label]
    for i, v in enumerate(values):
        out.append(f"  {v}: " + "; ".join(f"{m} {x[HOME[0]][f'h{i}']:.2f} (uc {x['universal_credit'][f'h{i}']:.0f} ca {x['carers_allowance'][f'e{i}'] + x['carer_support_payment'][f'e{i}']:.0f}/{x['carers_allowance'][f'y{i}'] + x['carer_support_payment'][f'y{i}']:.0f})" for m, x in res.items()))
    pytest.fail("WINDOW\n" + "\n".join(out), pytrace=False)
