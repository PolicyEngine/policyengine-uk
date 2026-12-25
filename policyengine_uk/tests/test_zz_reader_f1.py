"""A reader's throwaway table. Not for merging."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

REGION = dict(CARDIFF="WALES", GLASGOW_CITY="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
OUT = [("simulated_council_tax_reduction_benunit", 1, 3), ("council_tax_reduction_working_age_unearned_income", 52, 3), ("council_tax_reduction_working_age_earnings_disregard", 52, 3), ("council_tax_reduction_working_age_earned_income", 52, 3), ("council_tax_reduction_working_age_childcare_deduction", 52, 3)]


def pack(x, places):
    n = max(0, min(int(round(float(x) * 100)), 62**places - 1))
    s = ""
    for _ in range(places):
        s = DIGITS[n % 62] + s
        n //= 62
    return s


def build(year, homes, known):
    people, benunits, households = {}, {}, {}
    for i, (place, bens, home) in enumerate(homes):
        members = []
        for j, (fam, facts) in enumerate(bens):
            names = []
            for name, facts_p in fam:
                key = f"{name}{j}_{i}"
                names.append(key)
                people[key] = {k: {year: v} for k, v in facts_p.items() if k in known}
            members += names
            benunits[f"f{j}_{i}"] = {
                "members": names,
                "would_claim_council_tax_reduction": {year: True},
                **{k: {year: v} for k, v in facts.items() if k in known},
            }
        households[f"h{i}"] = {
            "members": members,
            "region": {year: REGION.get(place, "LONDON")},
            "local_authority": {year: place},
            **{k: {year: v} for k, v in home.items() if k in known},
        }
    return Simulation(situation=dict(people=people, benunits=benunits, households=households))


def test_table():
    lines = []
    known = CountryTaxBenefitSystem().variables
    for year in YEARS:
        homes = draw(year)
        sim = build(year, homes, known)
        first = np.cumsum([0] + [len(b) for _, b, _ in homes])[:-1]
        cols = []
        for name, scale, places in OUT:
            v = sim.calculate(name, year)
            v = np.asarray(v, dtype=float) / scale
            assert np.isfinite(v).all(), name
            if len(v) != len(homes):
                v = np.add.reduceat(v, first) if name == OUT[0][0] else v[first]
            cols.append((v, places))
        net = np.asarray(sim.calculate("household_net_income", year), float)
        ctb = np.asarray(sim.calculate("council_tax_benefit", year, map_to="household"), float)
        rest = np.round(net - ctb, 0)
        body = "".join("".join(pack(v[i], p) for v, p in cols) for i in range(len(homes)))
        lines.append(f"Y{year} rest {hashlib.sha256(rest.tobytes()).hexdigest()[:12]} sum {cols[0][0].sum():.2f}")
        lines += [f"T{year}:{k:05d}:" + body[k : k + 375] for k in range(0, len(body), 375)]
    lines += cases()
    pytest.fail("\n".join(lines), pytrace=False)



YEARS = [2015, 2018, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
N = 200


def draw(year):
    """Made-up homes. The same seed gives the same homes on every commit."""
    r = random.Random(f"f1-3638-{year}")
    out = []
    for i in range(N):
        place = r.choice(["CARDIFF"] * 9 + ["GLASGOW_CITY"] * 8 + ["MERTON", "WANDSWORTH", "BELFAST"])
        def adult(ages):
            a = dict(age=r.choice(ages))
            kind = r.random()
            if kind < 0.6:
                a["employment_income"] = r.choice([0, 520, 1149.20, 2600, 5200, 9500, 16000])
            if 0.45 < kind < 0.75:
                a["self_employment_income"] = r.choice([-2000, 0, 800, 2600, 15000])
            if kind < 0.75:
                a["weekly_hours"] = r.choice([0, 10, 15, 16, 24, 29, 30, 40])
            if r.random() < 0.4:
                a["private_pension_income"] = r.choice([0, 3000, 6000])
            if r.random() < 0.3:
                a["afcs"] = r.choice([0, 200, 520, 1560, 6000, -100])
            if r.random() < 0.12:
                a["widowed_parents_allowance"] = r.choice([300, 780, 2080, 7000])
            if r.random() < 0.1:
                a["is_disabled_for_benefits"] = True
            if r.random() < 0.1:
                a["spousal_maintenance_income"] = r.choice([500, 2000])
            return a
        fam = [("a", adult([19, 24, 25, 35, 35, 45, 60, 70]))]
        if r.random() < 0.4:
            b = adult([20, 25, 35, 44, 58])
            b["age"] = max(18, min(b["age"], fam[0][1]["age"] + 10))
            if abs(b["age"] - fam[0][1]["age"]) > 12:
                b["age"] = fam[0][1]["age"]
            fam.append(("b", b))
        for k in range(r.choice([0, 0, 0, 1, 2])):
            c = dict(age=r.choice([1, 5, 9, 12]))
            if r.random() < 0.6:
                c["childcare_expenses"] = r.choice([0, 1000, 5000, 7800])
            fam.append((f"c{k}", c))
        wtc = r.choice([0, 0, 400, 889.20, 2000, 4000, 9000]) if year < 2025 else r.choice([0, 0, 2000])
        ctc = r.choice([0, 0, 545, 3000])
        uc = r.random() < 0.12
        bens = [(fam, dict(would_claim_uc=uc) if uc else dict(would_claim_uc=False, working_tax_credit=wtc, child_tax_credit=ctc))]
        if r.random() < 0.15:
            bens.append(([("n", adult([23, 40, 68]))], dict(would_claim_uc=False, working_tax_credit=0, child_tax_credit=0)))
        home = dict(council_tax=r.choice([0, 900, 1500, 1800, 2300]), savings=r.choice([0, 0, 0, 7000, 16001]))
        out.append((place, bens, home))
    return out


def one(country, year, wtc=0, uc=False, reform=None, **p):
    child = p.pop("child", None)
    people = {"a": {k: {year: v} for k, v in p.items()}}
    if child:
        people["c"] = {k: {year: v} for k, v in child.items()}
    ben = {} if uc else dict(working_tax_credit={year: wtc}, child_tax_credit={year: 0})
    sim = Simulation(situation=dict(
        people=people,
        benunits={"f": dict(members=list(people), would_claim_uc={year: uc}, would_claim_council_tax_reduction={year: True}, **ben)},
        households={"h": dict(members=list(people), region={year: country}, council_tax={year: 1800}, savings={year: 0})},
    ), reform=reform)
    return [round(float(sim.calculate(n, year)[0]), 2) for n, _, _ in OUT]


def cases():
    out = []
    lone = dict(age=30, weekly_hours=16, employment_income=9500, child=dict(age=5, childcare_expenses=7800))
    for country in ("SCOTLAND", "WALES"):
        for year in (2019, 2020, 2021, 2022, 2024):
            out.append(f"CASE {country} {year} lone parent WTC 9000 {one(country, year, 9000, **lone)}")
            out.append(f"CASE {country} {year} single 35 30h pay 520 pension 6000 WTC 2000 {one(country, year, 2000, age=35, weekly_hours=30, employment_income=520, private_pension_income=6000)}")
            out.append(f"CASE {country} {year} self-employed 9000 WTC 2000 {one(country, year, 2000, age=35, weekly_hours=30, self_employment_income=9000)}")
        for afcs in (0, 1560):
            out.append(f"CASE {country} 2026 pension 6000 afcs {afcs} {one(country, 2026, 0, age=35, private_pension_income=6000, afcs=afcs)}")
            out.append(f"CASE {country} 2026 pension 6000 war widow {afcs} {one(country, 2026, 0, age=35, private_pension_income=6000, war_widows_pension=afcs)}")
            out.append(f"CASE {country} 2026 pensioner 14000 afcs {afcs} {one(country, 2026, 0, age=72, private_pension_income=16000, state_pension=0, afcs=afcs)}")
    try:
        ref = {"gov.local_authorities.wales.council_tax_reduction.working_age.armed_forces.payment": {"2026-01-01.2030-12-31": 1000}, "gov.local_authorities.wales.council_tax_reduction.working_age.armed_forces.family_cap": {"2026-01-01.2030-12-31": 1000}}
        out.append(f"CASE reform full disregard {one('WALES', 2026, 0, reform=ref, age=35, private_pension_income=6000, afcs=1560)}")
    except Exception as e:
        out.append(f"CASE reform {type(e).__name__}")
    return out
