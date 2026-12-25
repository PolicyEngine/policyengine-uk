"""Throwaway reader table: social rent. Not for merging."""

import base64
import json
import zlib
from random import Random

import pytest

from policyengine_uk import Simulation

OUT = ["uc_housing_costs_element", "housing_benefit_entitlement"]


def rooms_children(children):
    if not children:
        return 0
    (age, male), *rest = children
    best = 1 + rooms_children(rest)
    for i, (a, m) in enumerate(rest):
        if m == male or max(a, age) < 10:
            best = min(best, 1 + rooms_children(rest[:i] + rest[i + 1 :]))
    return best


def draw(r):
    """people (unit, facts), units, home, factor for the first family in UC and HB"""
    kind = r.choice("AABBCDEFGH")
    people, units = [], {"f": {}}
    pens = r.random() < 0.12
    age = r.choice([66, 70, 80]) if pens else r.choice([22, 35, 50, 60])
    age += 4 if pens else 0
    couple = kind == "B" or (kind in "CDEG" and r.random() < 0.4)
    people.append(("f", dict(age=age, is_household_head=True, is_claimant_or_partner=True, is_male=r.random() < 0.5)))
    if couple:
        people.append(("f", dict(age=max(18, age - r.choice([0, 1, 9])), is_claimant_or_partner=True)))
    kids = []
    if kind != "F":
        for _ in range(r.choice([0, 0, 1, 2, 3, 5])):
            k = (r.randint(0, 15), r.random() < 0.5)
            kids.append(k)
            people.append(("f", dict(age=k[0], is_male=k[1], is_claimant_or_partner=False)))
    uc, hb = 1, 1 + rooms_children(kids)
    uc += rooms_children(kids)
    teen = kind in "ABC" and r.random() < 0.25
    if teen:
        people.append(("f", dict(age=17, is_claimant_or_partner=False)))
        uc, hb = uc + 1, hb + 1
    if kind == "C":
        people.append(("n", dict(age=25, is_claimant_or_partner=True)))
        units["n"] = {}
        uc, hb = uc + 1, hb + 1
    if kind == "D":
        people.append(("n", dict(age=33, is_claimant_or_partner=True, rent_paid_as_lodger=3000)))
        units["n"] = {}
        hb += 1
    if kind == "E":
        people.append(("n", dict(age=33, is_claimant_or_partner=True)))
        units["n"] = dict(liable_for_share_of_household_rent=True)
        hb, uc = hb + 1, 99
    if kind == "F":
        people[0][1]["is_liable_for_household_rent"] = True
        people.append(("f", dict(age=25, is_claimant_or_partner=False, is_liable_for_household_rent=True)))
        hb, uc = hb + 1, 99
    if kind == "G":
        people.append(("f", dict(age=8, is_male=True, is_claimant_or_partner=False, is_looked_after_child=True)))
        hb, uc = hb + 1, uc + 1
    rent = r.choice([9600, 7000.37, 5200.01, 0, -50, 12345.67])
    if kind == "H":
        people.append(("n", dict(age=33, is_claimant_or_partner=True)))
        units["n"] = {}
        for _, p in people:
            if p.get("is_household_head") or p["age"] == 33:
                p["personal_rent"] = 4800
        rent, hb, uc = 9600, 99, 99
    rooms = r.choice([0, 1, 2, 2, 3, 3, 4, 5, 7])
    tenure = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
    nation = r.choice(["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
    for u in units.values():
        u.update(housing_benefit_applicable_income=0, housing_benefit_non_dep_deductions=0, uc_non_dep_deductions=0)

    def factor(allowed):
        spare = rooms - allowed
        if nation == "NORTHERN_IRELAND" or not tenure.startswith("RENT_FROM") or not rooms or spare <= 0:
            return 1
        return 0.86 if spare == 1 else 0.75

    f = [factor(uc), 1 if pens else factor(hb)]
    return kind, people, units, dict(rent=rent, num_bedrooms=rooms, tenure_type=tenure, region=nation), f


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, entry in enumerate(homes):
        if entry is None:
            continue
        kind, people, units, home, _ = entry
        for v in range(4):
            tag = f"{i}_{v}"
            ids = []
            members = {u: [] for u in units}
            seq = list(enumerate(people))
            if v % 2:
                seq = seq[::-1]
            for j, (u, p) in seq:
                p = dict(p)
                if v >= 2:
                    p.pop("is_claimant_or_partner", None)
                    p.pop("is_household_head", None)
                name = f"p{j}_{tag}"
                s["people"][name] = {k: {year: x} for k, x in p.items()}
                ids.append(name)
                members[u].append(name)
            for u, facts in units.items():
                s["benunits"][f"{u}_{tag}"] = {"members": members[u], **{k: {year: x} for k, x in facts.items()}}
            s["households"][f"h_{tag}"] = {"members": ids, **{k: {year: x} for k, x in home.items()}}
    return s


@pytest.mark.parametrize("part", range(4))
def test_table(part):
    rows = []
    for year in range(2015 + part, 2028, 4):
        r = Random(91000 + year)
        homes = [draw(r) for _ in range(120)]
        at = {}
        # An input entered for one home is a default for the rest, so split.
        for group in ("ABCDEG", "F", "H"):
            sit = build([h if h[0] in group else None for h in homes], year)
            sim = Simulation(situation=sit)
            vals = [sim.calculate(o, year) for o in OUT]
            for k, n in enumerate(sit["benunits"]):
                at[n] = [round(float(v[k]), 2) for v in vals]
        for i, (kind, people, units, home, f) in enumerate(homes):
            rows.append([year, i, kind, home["region"][:2], home["tenure_type"][5:], home["num_bedrooms"], f,
                         [[at[f"{u}_{i}_{v}"] for u in units] for v in range(4)]])
    text = base64.b64encode(zlib.compress(json.dumps(rows).encode(), 9)).decode()
    lines = [f"ZZ{part} {n:03d} {text[k:k + 370]}" for n, k in enumerate(range(0, len(text), 370))]
    pytest.fail("table\n" + "\n".join(lines), pytrace=False)
