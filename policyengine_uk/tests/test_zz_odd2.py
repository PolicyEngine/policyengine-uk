"""Throwaway: odd homes, every variable. Prints its results; never for merging."""

import base64
import json
import zlib

import numpy as np
import pytest

YEARS = (2015, 2017, 2018, 2022, 2026, 2030)


def homes(year, known):
    people, units, places = {}, {}, {}

    def y(values):
        return {k: {year: v} for k, v in values.items() if k in known}

    def home(name, families, extra=(), **facts):
        members = []
        for unit, (persons, unit_facts) in families.items():
            names = []
            for person, person_facts in persons.items():
                role = dict(is_claimant_or_partner=person_facts.get("age", 40) >= 16)
                people[f"{name}{person}"] = y(role | person_facts)
                names.append(f"{name}{person}")
            units[f"{name}{unit}"] = dict(members=names, **y(unit_facts))
            members += names
        members = [m for m in members if m[len(name) :] not in dict(extra)]
        places[name] = dict(members=members, **y(facts))
        for person, facts_ in extra:
            places[f"{name}far{person}"] = dict(members=[f"{name}{person}"], **y(facts_))

    rented = dict(rent=12_000, tenure_type="RENT_PRIVATELY", brma="MAIDSTONE")
    on = dict(would_claim_uc=True)
    joint = dict(would_claim_uc=True, liable_for_share_of_household_rent=True)
    a, b, n = dict(age=31), dict(age=29), dict(age=25)
    head = dict(age=31, is_household_head=True)
    grown = dict(age=25, is_claimant_or_partner=False)
    home("bare", {"A": ({"a": {}}, {})})
    home("plain", {"A": ({"a": a}, on), "B": ({"b": b}, joint), "N": ({"n": n}, {})}, **rented)
    home("inner", {"A": ({"a": head}, on), "B": ({"b": b, "n": grown}, joint)}, **rented)
    home("nohead", {"A": ({"a": dict(age=9)}, on), "B": ({"b": dict(age=5)}, joint)}, **rented)
    home("kids", {"A": ({"a": dict(age=15), "b": dict(age=2)}, on)}, **rented)
    home("empty", {"A": ({"a": head}, on), "Z": ({}, joint)}, **rented)
    home("old", {"A": ({"a": dict(age=70)}, on), "B": ({"b": b, "n": grown}, joint)}, **rented)
    home("minus", {"A": ({"a": head}, on), "B": ({"b": b}, joint)}, **(rented | dict(rent=-500)))
    home("zero", {"A": ({"a": head}, on), "B": ({"b": b, "n": grown}, joint)}, **(rented | dict(rent=0)))
    home("far", {"A": ({"a": head}, on), "B": ({"b": b, "k": dict(age=7)}, joint)}, extra=[("k", rented)], **rented)
    home("split", {"A": ({"a": head, "b": b}, on)}, extra=[("b", rented)], **rented)
    home("splitn", {"A": ({"a": head, "n": grown}, on), "B": ({"b": b}, joint)}, extra=[("n", rented)], **rented)
    home("own", {"A": ({"a": head}, on), "N": ({"n": n}, on)}, tenure_type="OWNED_WITH_MORTGAGE")
    for tenure in ("RENT_FROM_COUNCIL", "RENT_FROM_HA", "OWNED_OUTRIGHT"):
        home(tenure[-6:], {"A": ({"a": head, "m": grown}, on), "B": ({"b": b}, joint)}, **(rented | dict(tenure_type=tenure)))
    for region in ("NORTHERN_IRELAND", "SCOTLAND", "WALES"):
        home(region[:3], {"A": ({"a": head}, on), "B": ({"b": b, "n": grown}, joint)}, region=region, rent=9_000, tenure_type="RENT_PRIVATELY")
    big = {f"F{i}": ({f"p{i}": dict(age=20 + i)}, joint if i % 3 else {}) for i in range(40)}
    home("big", big, **rented)
    lodger = dict(age=34, rent_paid_as_lodger=4_000)
    home("lodge", {"A": ({"a": head}, on), "L": ({"l": lodger, "n": grown}, on)}, **rented)
    legacy = dict(claims_all_entitled_benefits=True, would_claim_uc=False)
    home("hb", {"A": ({"a": dict(age=70, housing_benefit_reported=1_000), "n": grown}, legacy), "B": ({"b": dict(age=29, housing_benefit_reported=1_000)}, legacy)}, **rented)
    return dict(people=people, benunits=units, households=places)


def test_odd():
    from policyengine_uk import Simulation
    from policyengine_uk.system import system

    out = {}
    for year in YEARS:
        sim = Simulation(situation=homes(year, system.variables))
        for name in sorted(system.variables):
            try:
                v = sim.calculate(name, year)
                if v.dtype.kind in "OUS":
                    v = np.asarray(v).astype(str)
                    s = zlib.crc32("|".join(v).encode())
                else:
                    v = np.asarray(v, dtype=float)
                    s = [round(float(np.nansum(v)), 1), int(np.isnan(v).sum())]
                    s.append(zlib.crc32(np.round(v, 1).tobytes()) % 10**6)
            except Exception as e:
                s = type(e).__name__
            out[f"{year} {name}"] = s
    names = sorted({k[5:] for k in out})
    for lost in ("uc_non_dependants_counted", "is_uc_non_dependant_of_household_head"):
        names = [n for n in names if n != lost]
    table = [
        [n]
        + [
            out[f"{y} {n}"]
            if isinstance(out[f"{y} {n}"], str)
            else zlib.crc32(json.dumps(out[f"{y} {n}"]).encode()) % 97
            for y in YEARS
        ]
        for n in names
    ]
    raw = json.dumps(table, separators=(",", ":"))
    digest = {y: zlib.crc32(json.dumps([out[f"{y} {n}"] for n in names]).encode()) for y in YEARS}
    text = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    lines = [f"@{i:03d}{text[j : j + 370]}" for i, j in enumerate(range(0, len(text), 370))]
    pytest.fail(f"RESULTS {len(names)} {digest}\n" + "\n".join(lines), pytrace=False)
