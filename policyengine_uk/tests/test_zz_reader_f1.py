"""A reader's throwaway table. Not for merging."""

import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

REGION = dict(CARDIFF="WALES", GLASGOW_CITY="SCOTLAND", BELFAST="NORTHERN_IRELAND", OXFORD="SOUTH_EAST")
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
OUT = [("simulated_council_tax_reduction_benunit", 1, 3), ("council_tax_reduction_applicable_amount", 52, 3), ("council_tax_reduction_working_age_earnings_disregard", 52, 3)]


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


FLAGS = ("esa_includes_support_component", "uc_limited_capability_for_work", "uc_limited_capability_for_WRA",
         "had_main_phase_esa_claim", "has_converted_esa_award", "receives_limited_capability_for_work_credits")


def one(people, year=2026, area="MERTON", reform=None, **ben):
    known = CountryTaxBenefitSystem().variables
    return Simulation(
        situation=dict(
            people={k: {a: {year: b} for a, b in v.items() if a in known} for k, v in people.items()},
            benunits={"f": dict(members=list(people), would_claim_uc={year: False}, would_claim_council_tax_reduction={year: True}, **{a: {year: b} for a, b in ben.items()})},
            households={"h": dict(members=list(people), region={year: "LONDON"}, local_authority={year: area}, council_tax={year: 1500})},
        ),
        reform=reform,
    )


def cells(sim, year=2026):
    return [round(float(sim.calculate(n, year)[0]), 2) for n, _, _ in OUT]


def test_table():
    lines = []
    known = CountryTaxBenefitSystem().variables
    W = dict(age=40, employment_income=12000, weekly_hours=20)
    cases = {
        "partner ESA 4000, no flags": {"w": W, "p": dict(age=42, esa_contrib=4000)},
        "partner ESA 4000, WRAG": {"w": W, "p": dict(age=42, esa_contrib=4000, esa_includes_support_component=False, uc_limited_capability_for_work=True)},
        "partner ESA 4000, support True": {"w": W, "p": dict(age=42, esa_contrib=4000, esa_includes_support_component=True)},
        "partner ESA 4000, disabled": {"w": W, "p": dict(age=42, esa_contrib=4000, is_disabled_for_benefits=True)},
        "partner ESA 4000 disabled, support True": {"w": W, "p": dict(age=42, esa_contrib=4000, is_disabled_for_benefits=True, esa_includes_support_component=True)},
        "APPLICANT ESA disabled support True, worker partner": {"p": dict(age=42, esa_contrib=4000, is_disabled_for_benefits=True, esa_includes_support_component=True, is_council_tax_reduction_applicant=True), "w": W},
        "single worker ESA 4000 no flags": {"w": dict(age=40, employment_income=5200, weekly_hours=16, esa_contrib=4000)},
        "single ESA 7000, pension 3000, no flags": {"w": dict(age=40, esa_contrib=7000, private_pension_income=3000)},
        "single ESA 7000, pension 3000, disabled": {"w": dict(age=40, esa_contrib=7000, private_pension_income=3000, is_disabled_for_benefits=True)},
        "single ESA 7000, pension 3000, disabled LCW": {"w": dict(age=40, esa_contrib=7000, private_pension_income=3000, is_disabled_for_benefits=True, uc_limited_capability_for_work=True, uc_limited_capability_for_WRA=False)},
        "single no ESA disabled LCW, pension 9000": {"w": dict(age=40, private_pension_income=9000, is_disabled_for_benefits=True, uc_limited_capability_for_work=True, uc_limited_capability_for_WRA=False)},
        "single no ESA disabled LCWRA, pension 9000": {"w": dict(age=40, private_pension_income=9000, is_disabled_for_benefits=True, uc_limited_capability_for_WRA=True)},
        "childcare: partner ESA no flags": {"w": dict(age=40, employment_income=13000, weekly_hours=30), "p": dict(age=42, esa_contrib=4000), "c": dict(age=5, childcare_expenses=9100)},
        "partner income-related report": {"w": W, "p": dict(age=42, esa_income_reported=4000)},
    }
    for area in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"):
        for name, people in cases.items():
            lines.append(f"CASE {area[:3]} {name}: {cells(one(people, area=area))}")
    base = one(cases["partner ESA 4000, support True"])
    branch = base.get_branch("extra")
    lines.append(f"CASE branch {cells(branch)} clone {cells(base.clone())} original {cells(base)}")
    sim = one(cases["partner ESA 4000, no flags"])
    sim.set_input("esa_includes_support_component", 2026, np.array([False, True]))
    lines.append(f"CASE set later {cells(sim)}")
    if "council_tax_reduction_esa_component" in known:
        ref = {"gov.local_authorities.merton.council_tax_reduction.working_age.esa_component.support": {"2026-01-01.2030-12-31": 80}}
        lines.append(f"CASE reform support to 80: {cells(one(cases['partner ESA 4000, support True'], reform=ref))}")
    for year in (2025, 2026):
        for kind in ("bare", "disabled"):
            homes = draw(year)
            for _, bens, _ in homes:
                for fam, _ in bens:
                    for _, p in fam:
                        for f in FLAGS:
                            p.pop(f, None)
                        if kind == "disabled" and (p.get("esa_contrib", 0) > 0 or "pip_dl_category" in p):
                            p["is_disabled_for_benefits"] = True
            sim = build(year, homes, known)
            first = np.cumsum([0] + [len(b) for _, b, _ in homes])[:-1]
            cols = []
            for name, scale, places in OUT:
                v = np.asarray(sim.calculate(name, year), dtype=float) / scale
                v = np.add.reduceat(v, first) if name == OUT[0][0] else v[first]
                cols.append((v, places))
            body = "".join("".join(pack(v[i], p) for v, p in cols) for i in range(len(homes)))
            tag = year + (0 if kind == "bare" else 1000)
            lines.append(f"Y{tag} sum {cols[0][0].sum():.2f} {hashlib.sha256(body.encode()).hexdigest()[:10]}")
            lines += [f"T{tag}:{k:05d}:" + body[k : k + 378] for k in range(0, 378 * 4, 378)]
    pytest.fail("\n".join(lines), pytrace=False)


YEARS = [2015, 2019, 2022, 2023, 2024, 2025, 2026]
N = 420


def draw(year):
    """Made-up homes. The same seed gives the same homes on every commit."""
    r = random.Random(f"f1-3612-{year}")
    out = []
    for i in range(N):
        place = r.choice(
            ["MERTON", "NEWHAM", "KINGSTON_UPON_THAMES"] * 6
            + ["WANDSWORTH", "WESTMINSTER", "OXFORD", "CARDIFF", "GLASGOW_CITY", "BELFAST"]
        )
        def adult(first):
            a = dict(age=r.choice([18, 22, 24, 25, 40, 40, 55, 60, 64, 66, 80] if first else [17, 23, 25, 42, 42, 58, 64, 70]))
            a["employment_income"] = r.choice([0, 0, 1000, 5200, 8000, 12000, 20000])
            a["weekly_hours"] = r.choice([0, 10, 16, 30, 35]) if a["employment_income"] else 0
            if r.random() < 0.15:
                a["self_employment_income"] = r.choice([-3000, 0, 1300, 9000])
                a["weekly_hours"] = max(a["weekly_hours"], 16)
            if r.random() < 0.4:
                a["private_pension_income"] = r.choice([0, 2000, 6000, 9000])
            if r.random() < 0.55:
                a["esa_contrib"] = r.choice([0.0, 1000, 4000, 6000])
            for name, p in (
                ("esa_includes_support_component", 0.45),
                ("uc_limited_capability_for_work", 0.45),
                ("uc_limited_capability_for_WRA", 0.3),
                ("had_main_phase_esa_claim", 0.35),
                ("has_converted_esa_award", 0.1),
                ("receives_limited_capability_for_work_credits", 0.3),
            ):
                if r.random() < p:
                    a[name] = r.random() < 0.65
            if r.random() < 0.15:
                a["pip_dl_category"] = r.choice(["STANDARD", "ENHANCED"])
            if r.random() < 0.05:
                a["is_blind"] = True
            return a
        fam = [("a", adult(True))]
        if r.random() < 0.5:
            fam.append(("b", adult(False)))
            if r.random() < 0.4:
                r.choice(fam)[1]["is_council_tax_reduction_applicant"] = True
        for k in range(r.choice([0, 0, 1, 2, 3])):
            c = dict(age=r.choice([0, 3, 5, 8, 12, 15, 16, 18]))
            if r.random() < 0.6:
                c["childcare_expenses"] = r.choice([0, 1000, 5000, 9100, 12000])
            fam.append((f"c{k}", c))
        bens = [(fam, dict(would_claim_uc=r.random() < 0.12))]
        if r.random() < 0.2:
            bens.append(([("n", adult(True))], dict(would_claim_uc=False)))
        home = dict(
            council_tax=r.choice([0, 900, 1500, 1800, 2300]),
            savings=r.choice([0, 0, 0, 7000, 15999, 16001]),
        )
        out.append((place, bens, home))
    return out
