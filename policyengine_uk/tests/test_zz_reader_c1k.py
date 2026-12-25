"""Throwaway reader table: which partner holds the carer benefit. Not for merging.

zz_main_award.py and zz_main_element.py are main's files. The test runs each
home under them and under this commit's own rules."""

import hashlib
import importlib.util
import sys
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation

ELEMENT = "uc_carer_element_included_for_claimant"
LIMIT = "limit_carer_benefit_to_one_partner"


def load(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AWARD, ELEM = load("zz_main_award"), load("zz_main_element")


@contextmanager
def as_main(sim, on):
    undo = []
    if on:
        variables = sim.tax_benefit_system.variables
        spaces = [vars(m) for n, m in list(sys.modules.items()) if n.startswith("policyengine_uk.") and hasattr(m, LIMIT)]
        for v in variables.values():
            spaces += [f.__globals__ for f in v.formulas.values() if LIMIT in getattr(f, "__globals__", {})]
        for s in spaces:
            if s[LIMIT] is not getattr(AWARD, LIMIT):
                undo.append((s, LIMIT, s[LIMIT]))
                s[LIMIT] = getattr(AWARD, LIMIT)
        formulas = variables[ELEMENT].formulas
        key = list(formulas)[0]
        undo.append((formulas, key, formulas[key]))
        formulas[key] = getattr(ELEM, ELEMENT).formula
        assert len(undo) >= 4, len(undo)
    try:
        yield
    finally:
        for s, k, old in undo:
            s[k] = old


def draw(r):
    old = r.random() < 0.3
    young = r.choice([22, 35, 50, 60])
    gap = r.choice([0, 0, 1, 4, 8]) if not old else 70 - young if young == 60 else 0
    first = dict(age=young + gap)
    second = dict(age=young)
    for p in (first, second):
        p.update(
            care_hours=r.choice([35, 35, 35, 35, 10]),
            would_claim_carers_allowance=r.random() < 0.85,
            is_disabled_for_benefits=r.random() < 0.3,
            employment_income_before_lsr=r.choice([0, 0, 0, 4000, 9500, 30000]),
            self_employment_income=r.choice([0, 0, 0, 0, 3000, -800]),
            hours_worked=0,
            private_pension_income=r.choice([0, 0, 0, 20000]) if p["age"] >= 58 else 0,
            state_pension=9000 if p["age"] >= 68 else 0,
            esa_contrib=r.choice([0, 0, 0, 7000]) if p["age"] < 66 else 0,
            qualifies_for_apprentice_minimum_wage=r.random() < 0.1,
        )
        if p["employment_income_before_lsr"] or p["self_employment_income"]:
            p["hours_worked"] = r.choice([600, 1000, 1800])
    kids = [dict(age=8, dla_sc_category="HIGHER")] if r.random() < 0.5 else []
    if r.random() < 0.4 and young < 60:
        kids.append(dict(age=r.choice([2, 3])))
    head = r.random() < 0.5  # the first (elder or equal) partner is the head
    claims = r.random() < 0.65
    region = r.choice(["NORTH_WEST", "LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
    return [first, second], kids, head, claims, region


BASE = dict(care_hours=0, would_claim_carers_allowance=False, is_disabled_for_benefits=False, employment_income_before_lsr=0, self_employment_income=0, hours_worked=0, private_pension_income=0, state_pension=0, esa_contrib=0, qualifies_for_apprentice_minimum_wage=False, dla_sc_category="NONE")
# 0: nobody has a role or is a head. 1: roles and a stated family head.
# 2: roles and a stated household head only.
GROUPS = (0, 1, 2)


def build(homes, year, group):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (couple, kids, head, claims, region) in enumerate(homes):
        for rev in (0, 1):
            t = f"{i}_{rev}"
            people = [(f"a{t}", couple[0]), (f"b{t}", couple[1])] + [(f"k{n}_{t}", k) for n, k in enumerate(kids)]
            for j, (name, facts) in enumerate(people):
                facts = {**BASE, **facts}
                if group:
                    facts["is_claimant_or_partner"] = j < 2
                    facts["is_benunit_head" if group == 1 else "is_household_head"] = j == (0 if head else 1)
                people[j] = (name, facts)
            if rev:
                people = people[::-1]
            for name, facts in people:
                s["people"][name] = {k: {year: v} for k, v in facts.items()}
            ids = [n for n, _ in people]
            s["benunits"][f"u{t}"] = {"members": ids, "would_claim_uc": {year: claims}}
            s["households"][f"h{t}"] = {"members": ids, "region": {year: region}, "rent": {year: 7000}, "tenure_type": {year: "RENT_FROM_COUNCIL"}}
    return s


FAMILY = ["household_net_income", "universal_credit", "uc_carer_element", "extended_childcare_entitlement", "household_tax"]
PERSON = ["carers_allowance", "carer_support_payment", "is_entitled_to_carer_benefit", ELEMENT, "uc_limited_capability_for_WRA"]


def results(s, year, main):
    sim = Simulation(situation=s)
    with as_main(sim, main):
        out = {}
        for v in FAMILY:
            a = np.asarray(sim.calculate(v, year), dtype=float)
            assert len(a) == len(s["households"]), v
            out[v] = dict(zip(s["households"], a.round(2).tolist()))
        for v in PERSON:
            out[v] = dict(zip(s["people"], np.asarray(sim.calculate(v, year), dtype=float).round(2).tolist()))
    return out


@pytest.mark.parametrize("part", range(4))
def test_table(part):
    c, rows, digest = Counter(), [], {True: hashlib.sha256(), False: hashlib.sha256()}
    for year in range(2015 + part, 2031, 4):
        r = Random(33820 + year)
        homes = [draw(r) for _ in range(110)]
        for group in GROUPS:
            s = build(homes, year, group)
            res = {m: results(s, year, m) for m in (True, False)}
            for m in res:
                digest[m].update(repr(res[m]).encode())
            for i, (couple, kids, head, claims, region) in enumerate(homes):
                c["homes"] += 1
                for m, name in ((True, "main"), (False, "branch")):
                    x = res[m]
                    if abs(x[FAMILY[0]][f"h{i}_0"] - x[FAMILY[0]][f"h{i}_1"]) > 0.02:
                        c[f"order moves net income, {name}, group {group}"] += 1
                    if any(x[v][f"{p}{i}_0"] != x[v][f"{p}{i}_1"] for v in PERSON[2:4] for p in "ab"):
                        c[f"order moves holder, {name}, group {group}"] += 1
                for rev in (0, 1):
                    t = f"{i}_{rev}"
                    a, b = res[True], res[False]
                    d = {v: round(b[v][f"h{t}"] - a[v][f"h{t}"], 2) for v in FAMILY}
                    if not any(abs(z) > 0.02 for z in d.values()):
                        continue
                    who = lambda x, v: "".join(p for p in "ab" if x[v][p + t])
                    ent, el = PERSON[2], ELEMENT
                    lim = who(b, PERSON[4])
                    law = d["uc_carer_element"] < 0 and who(b, ent) and who(b, ent) in lim and who(a, ent) == who(b, ent)
                    kind = "law" if law else "moved" if who(a, ent) != who(b, ent) else "other"
                    n = d[FAMILY[0]]
                    c[f"{kind}, group {group}, {'loses' if n < -0.02 else 'gains' if n > 0.02 else 'same'}"] += 1
                    if not law:
                        f = [{k: v for k, v in p.items() if v not in (0, False) and k not in ("care_hours", "would_claim_carers_allowance", "hours_worked")} for p in couple]
                        short = " | ".join(" ".join(f"{k[:9]}={v}" for k, v in p.items()) for p in f)
                        rows.append((n, f"{n} {year} g{group} r{rev} {region[:5]} head={'ab'[not head]} uc={int(claims)} kids={[k['age'] for k in kids]} {short} lim={lim} ent {who(a, ent)}>{who(b, ent)} el {who(a, el)}>{who(b, el)} cc{d['extended_childcare_entitlement']} uc{d['universal_credit']} tax{d['household_tax']}"))
    rows.sort()
    text = [f"TABLE {part} main {digest[True].hexdigest()[:16]} here {digest[False].hexdigest()[:16]}"]
    text += [f"{k}: {v}" for k, v in sorted(c.items())]
    text = [" ; ".join(text[k : k + 4]) for k in range(0, len(text), 4)]
    text += [x for _, x in rows[:9]] + ["..."] + [x for _, x in rows[-3:]]
    pytest.fail("\n".join(text), pytrace=False)
