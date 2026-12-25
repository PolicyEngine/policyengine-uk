"""A reader's throwaway table. Not for merging."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

REGION = dict(CARDIFF="WALES", GLASGOW_CITY="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
OUT = [("simulated_council_tax_reduction_benunit", 1, 3), ("council_tax_reduction_applicable_income", 52, 3), ("council_tax_reduction_applicable_amount", 52, 3), ("council_tax_reduction_working_age_earned_income", 52, 3), ("council_tax_reduction_working_age_earnings_disregard", 52, 3), ("council_tax_reduction_working_age_childcare_deduction", 52, 3)]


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
        lines += [f"T{year}:{k:05d}:" + body[k : k + 378] for k in range(0, len(body), 378)]
    lines += elsewhere(known)
    pytest.fail("\n".join(lines), pytrace=False)



YEARS = [2023, 2024, 2025, 2026]
N = 380


def draw(year, places=None, n=N):
    """Made-up homes. The same seed gives the same homes on every commit."""
    r = random.Random(f"f1-3513-{year}-{places}")
    out = []
    for i in range(n):
        place = r.choice(places or ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"])
        couple = r.random() < 0.45
        def adult(age, worker):
            a = dict(age=age)
            if worker:
                a["weekly_hours"] = r.choice([15, 16, 16, 24, 30, 35])
                k = r.random()
                if k < 0.8:
                    a["employment_income"] = r.choice([1000, 3000, 8000, 11000, 12000, 15000, 19000, 24000, 30000, 34000])
                if k > 0.65:
                    a["self_employment_income"] = r.choice([-4000, -1000, -1, 0, 1, 100, 2600, 12000])
            elif r.random() < 0.15:
                a["self_employment_income"] = r.choice([-1000, 0, 10])
            if r.random() < 0.3:
                a["private_pension_income"] = r.choice([0, 3000, 6000, 12000])
            if r.random() < 0.2:
                a["employee_pension_contributions"] = r.choice([0, 500, 3600])
            return a
        fam = [("a", adult(r.choice([24, 30, 35, 40, 50]), r.random() < 0.9))]
        if couple:
            b = adult(max(20, fam[0][1]["age"] + r.choice([-3, 0, 4])), r.random() < 0.4)
            k = r.random()
            if k < 0.25:
                b["limited_capability_for_work_for_196_days"] = True
            elif k < 0.45:
                b["pip_dl_category"] = "STANDARD"
            elif k < 0.55:
                b["is_disabled_for_benefits"] = True
            elif k < 0.7:
                b.update(esa_contrib=4000, esa_includes_support_component=True)
            fam.append(("b", b))
        for k in range(r.choice([0, 1, 1, 2, 2, 3])):
            c = dict(age=r.choice([0, 3, 5, 8, 11, 14, 15, 16]))
            if r.random() < 0.75:
                c["childcare_expenses"] = r.choice([0, 500, 2600, 7800, 9100, 9101, 20000, -50])
            if r.random() < 0.15:
                c["council_tax_reduction_eligible_childcare_expenses"] = r.choice([0, 1000, 5000])
            fam.append((f"c{k}", c))
        if r.random() < 0.12:
            fam[0][1]["childcare_expenses"] = r.choice([2600, 15600])
        facts = dict(would_claim_uc=r.random() < 0.08)
        if not facts["would_claim_uc"]:
            facts["working_tax_credit"] = r.choice([0, 0, 1500, 6000]) if year < 2025 else 0
            facts["child_tax_credit"] = r.choice([0, 0, 3000]) if year < 2025 else 0
        if r.random() < 0.15:
            facts["council_tax_reduction_family_premium_protected"] = True
        if r.random() < 0.15:
            facts["council_tax_reduction_claim_before_april_2017"] = True
        bens = [(fam, facts)]
        if r.random() < 0.12:
            bens.append(([("n", adult(r.choice([23, 45]), True))], dict(would_claim_uc=False)))
        out.append((place, bens, dict(council_tax=r.choice([0, 900, 1500, 2000, 2300]), savings=r.choice([0, 0, 0, 7000]))))
    return out


def elsewhere(known):
    out = []
    for year in (2015, 2016, 2017, 2020, 2022, 2024, 2026):
        row = []
        for place in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER", "OXFORD", "CARDIFF", "GLASGOW_CITY", "BELFAST"):
            homes = draw(year, (place,), 40)
            for _, bens, _ in homes:
                for fam, facts in bens:
                    facts.pop("council_tax_reduction_family_premium_protected", None)
                    facts.pop("council_tax_reduction_claim_before_april_2017", None)
            v = np.asarray(build(year, homes, known).calculate("simulated_council_tax_reduction_benunit", year), float)
            row.append(f"{place[:4]} {v.sum():.2f} {hashlib.sha256(np.round(v, 1).tobytes()).hexdigest()[:6]}")
        out.append(f"E{year} " + " | ".join(row))
    return out
