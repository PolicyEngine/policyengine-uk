"""Throwaway comparison of drawn homes. Not for merging."""

import base64
import struct
import zlib
from random import Random

YEARS = list(range(2015, 2031))
PER_YEAR = 84
OUT = [
    "housing_benefit", "universal_credit", "working_tax_credit", "child_tax_credit", "income_support",
    "council_tax_reduction", "winter_heating_payment", "pension_credit", "household_net_income",
]
LONDON = ["MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER"]


def adult(r, age, nation, year, route, first):
    works = r.random() < (0.55 if age < 66 else 0.12)
    p = dict(age=age, is_claimant_or_partner=True)
    if works:
        key = r.choice(["employment_income"] * 4 + ["self_employment_income"])
        p[key] = r.choice([-3000, 0]) if key == "self_employment_income" and r.random() < 0.4 else r.randint(10, 300) * 100
        p["hours_worked"] = r.choice([8, 15.9, 16, 20, 30, 37]) * 52
    award = r.choice(["none"] * 5 + ["pip", "pip", "pip", "dla", "dla", "aa", "afip", "sda", "cdp"])
    if award == "pip":
        p["pip_dl_category"] = r.choice(["NONE", "STANDARD", "ENHANCED"])
        p["pip_m_category"] = r.choice(["STANDARD", "ENHANCED"])
    if award == "dla":
        p["dla_sc_category"] = r.choice(["NONE", "LOWER", "MIDDLE", "HIGHER"])
        p["dla_m_category"] = r.choice(["LOWER", "HIGHER"])
    if award in ("aa", "afip", "sda", "cdp"):
        name = dict(aa="attendance_allowance", afip="armed_forces_independence_payment", sda="sda_reported", cdp="child_disability_payment")[award]
        p[name] = r.choice([0, 3000, 5000])
    if award != "none" and r.random() < 0.3:
        p["is_disabled_for_benefits"] = True
    if route == "hb" and first:
        p["housing_benefit_reported"] = 1
        if year < 2025:
            p["working_tax_credit_reported"] = 1
            p["child_tax_credit_reported"] = 1
    if route == "is" and first:
        p.update(housing_benefit_reported=1, income_support_reported=1000, is_carer_for_benefits=True)
    if first and r.random() < 0.6:
        p["council_tax_benefit_reported"] = 100
    if age >= 66:
        p["state_pension_reported"] = r.randint(50, 110) * 100
    return p


def draw(year):
    r = Random(77_000 + year)
    homes = []
    for i in range(PER_YEAR):
        nation = r.choice(["ENGLAND", "LONDON", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        kind = r.choice(["single", "single", "couple", "couple", "lone parent", "family", "pensioner", "pension couple", "mixed age", "two families", "joint tenants"])
        fams = []
        for f in range(2 if kind in ("two families", "joint tenants") else 1):
            age = r.randint(67, 85) if kind.startswith("pension") else r.randint(56, 64) if kind == "mixed age" else r.randint(19, 64)
            route = r.choice(["hb", "hb", "uc", "is"])
            people = [adult(r, age, nation, year, route, True)]
            if kind in ("couple", "family", "pension couple", "mixed age"):
                other = r.randint(68, 74) if kind == "mixed age" else max(19, age - r.randint(0, 3))
                people.append(adult(r, other, nation, year, route, False))
            if kind in ("family", "lone parent"):
                people[0]["age"] = max(people[0]["age"], 30)
                for _ in range(r.randint(1, 3)):
                    people.append(dict(age=r.randint(0, 15), is_male=r.random() < 0.5, is_claimant_or_partner=False))
            fams.append(dict(route=route, people=people))
        if len(fams) == 2:
            fams[0]["people"][0]["is_household_head"] = True
        tenure = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        homes.append(dict(
            nation=nation, kind=kind, fams=fams, tenure=tenure, rooms=r.choice([0, 1, 2, 2, 3, 3, 4, 5]),
            rent=0 if tenure.startswith("OWN") else r.choice([0, -50, r.randint(20, 150) * 100, r.randint(20, 150) * 100, r.randint(20, 150) * 100]),
            la=r.choice(LONDON), tax=r.choice([0, 1200, 1800]),
        ))
    return homes


def situation(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = []
            for j, p in enumerate(fam["people"]):
                n = f"p{i}_{f}_{j}"
                m.append(n)
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            every += m
            b = {"members": m, "would_claim_uc": {year: fam["route"] == "uc"}}
            b.update(claims_universal_credit={year: fam["route"] == "uc"}, would_claim_uc_at_legacy_closure={year: False})
            if f == 1 and h["kind"] == "joint tenants":
                b["liable_for_share_of_household_rent"] = {year: True}
            s["benunits"][f"b{i}_{f}"] = b
        d = {"tenure_type": h["tenure"], "rent": h["rent"], "num_bedrooms": h["rooms"], "council_tax": h["tax"]}
        if h["nation"] == "LONDON":
            d["local_authority"] = h["la"]
        elif h["nation"] == "ENGLAND":
            d["local_authority"] = "MAIDSTONE"
        else:
            d.update(country=h["nation"], region=h["nation"])
        s["households"][f"h{i}"] = {"members": every, **{k: {year: v} for k, v in d.items()}}
    return s


def test_table():
    import pytest

    from policyengine_uk import Simulation

    cols = [[] for _ in OUT]
    for year in YEARS + [2019, 2024]:
        extra = {}
        if len(cols[0]) >= len(YEARS) * PER_YEAR:
            extra["reform"] = {
                "gov.dwp.disability_premia.disability_single": {f"{year}-01-01.{year}-12-31": 70},
                "gov.dwp.disability_premia.disability_couple": {f"{year}-01-01.{year}-12-31": 0},
                "gov.dwp.housing_benefit.means_test.withdrawal_rate": {f"{year}-01-01.{year}-12-31": 0.5},
            }
        sim = Simulation(situation=situation(draw(year), year), **extra)
        for c, name in zip(cols, OUT):
            c += [round(100 * float(x)) for x in sim.calculate(name, year, map_to="household")]
    raw = b"".join(struct.pack(f"<{len(c)}i", *c) for c in cols)
    raw = b"".join(raw[k::4] for k in range(4))
    text = base64.b85encode(zlib.compress(raw, 9)).decode()
    lines = [text[k:k + 385] for k in range(0, len(text), 385)]
    pytest.fail("\n".join([f"BEGIN {len(lines)}"] + [f"~{x}" for x in lines] + ["END"]), pytrace=False)
