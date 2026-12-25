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


def test_times_and_rates():
    import time
    out = []
    for year in (2018, 2026):
        r = Random(5 + year)
        s = build([draw(r) for _ in range(300)], year, 1)
        for which in ("main", "here", "main", "here"):
            sim = Simulation(situation=s)
            with T.rules(sim, which):
                t = time.time()
                sim.calculate("household_net_income", year)
                out.append(f"{year} {which}: household_net_income for 600 homes {time.time() - t:.1f} s")
    # Marginal rate where the award is close to nil
    for pay in (8_000, 8_600):
        for pension in (3_500, 4_000):
            people = {"e": {**BASE, "age": 70, "state_pension": 11_500, "private_pension_income": pension}, "y": {**BASE, "age": 60, "is_disabled_for_benefits": True, "employment_income_before_lsr": pay, "hours_worked": 600}}
            people = {n: {k: {2026: v} for k, v in {**f, "care_hours": 35, "would_claim_carers_allowance": True, "is_claimant_or_partner": True, "is_benunit_head": n == "y"}.items()} for n, f in people.items()}
            s = {"people": people, "benunits": {"u": {"members": ["e", "y"], "would_claim_uc": {2026: True}}}, "households": {"h": {"members": ["e", "y"], "region": {2026: "NORTH_WEST"}}}}
            for which in ("main", "here"):
                sim = Simulation(situation=s)
                with T.rules(sim, which):
                    out.append(f"pay {pay} pension {pension} {which}: rate {sim.calculate('marginal_tax_rate', 2026).round(3).tolist()} uc {sim.calculate('universal_credit', 2026).round(2).tolist()} ca {sim.calculate('carers_allowance', 2026).round(2).tolist()} net {sim.calculate('household_net_income', 2026).round(2).tolist()}")
    pytest.fail("TIMES\n" + "\n".join(out), pytrace=False)
