"""Throwaway comparison on made-up households. Not for merging."""

import base64
import hashlib
import json
import random
import zlib

SMI = "support_for_mortgage_interest_"
OUT = (
    "universal_credit pension_credit housing_benefit income_support esa_income jsa_income "
    "child_benefit income_tax national_insurance household_market_income household_benefits "
    "household_net_income hbai_household_net_income gov_spending gov_balance household_tax "
    "council_tax_benefit winter_heating_payment warm_home_discount"
).split()
REGIONS = ["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTHERN_IRELAND"]
DEBTS = [20_000, 26_000, 57_000, 100_000, 180_000, 200_000, 250_000]
OWNERS = ["Eend", "Eend", "Eend", "EendC", "Euc", "Esaved", "UC", "PC", "IS", "JSA"]
KINDS = ["esaT", "esaF", "esaF", "esaStay", "is", "jsa", "ctc", "uc0", "ucPT", "w9", "w40", "ft40", "none"]


def person(age, **k):
    return {
        "age": age,
        "is_claimant_or_partner": True,
        "is_in_full_time_education": False,
        "smi_esa_assessment_phase": False,
        "esa_income_reported": 0,
        "esa_income_appointee_saving": False,
        "income_support_reported": 0,
        "jsa_income_reported": 0,
        "child_tax_credit_reported": 0,
        "employment_income": 0,
        "weekly_hours": 0,
        **k,
    }


def unit(debt=0, **k):
    return {
        "would_claim_uc": False,
        "would_claim_uc_at_legacy_closure": True,
        "would_claim_pc": False,
        "would_claim_housing_benefit": False,
        "income_support": 0,
        "claimant_or_partner_jsa_income": 0,
        SMI + "loan_capital": debt,
        **k,
    }


def owner(kind, debt):
    age = 75 if kind == "PC" else 50
    if kind[0] == "E":
        f = unit(debt, would_claim_uc_at_legacy_closure=kind == "Euc")
        m = [person(age, esa_income_reported=4000, esa_income_appointee_saving=kind == "Esaved")]
        if kind == "EendC":
            m.append(person(23))
        return f, m
    extra = {
        "UC": dict(would_claim_uc=True),
        "PC": dict(would_claim_pc=True),
        "IS": dict(income_support=4000),
        "JSA": dict(claimant_or_partner_jsa_income=4000),
        "none": {},
    }[kind]
    return unit(debt, **extra), [person(age)]


def adult(kind, age, year):
    if kind in ("esaT", "esaF", "esaStay"):
        return (
            unit(would_claim_uc_at_legacy_closure=kind != "esaStay"),
            [person(age, esa_income_reported=3700, smi_esa_assessment_phase=kind == "esaT")],
        )
    if kind == "is":
        return unit(income_support=3700 if year == 2025 else 0), [person(age, income_support_reported=3700)]
    if kind == "jsa":
        return unit(claimant_or_partner_jsa_income=3700 if year == 2025 else 0), [person(age, jsa_income_reported=3700)]
    if kind == "ctc":
        return unit(), [person(age, child_tax_credit_reported=3000)]
    if kind == "uc0":
        return unit(would_claim_uc=True), [person(age)]
    if kind == "ucPT":
        return unit(would_claim_uc=True), [person(age, employment_income=3000, weekly_hours=6)]
    if kind == "w9":
        return unit(), [person(age, employment_income=9000, weekly_hours=35)]
    if kind == "w40":
        return unit(), [person(age, employment_income=40_000, weekly_hours=35)]
    if kind == "ft40":
        return unit(), [person(age, employment_income=40_000, weekly_hours=35, is_in_full_time_education=True)]
    return unit(), [person(age)]


def draw(year, n, mortgage=True):
    rng = random.Random(f"b2-{year}-{mortgage}")
    homes = []
    for _ in range(n):
        o = [(rng.choice(OWNERS), rng.choice(DEBTS) if mortgage else 0)]
        if rng.random() < 0.35:
            o.append((rng.choice(["PC", "UC", "Eend", "Esaved"]), rng.choice(DEBTS) if mortgage else 0))
        a = [(rng.choice(KINDS), rng.choice([18, 19, 21, 23, 24, 25, 27, 30])) for _ in range(rng.choice([1, 1, 2, 3]))]
        homes.append((rng.choice(REGIONS), o, a))
    return homes


def simulate(homes, year, outputs, reform=None, order=None):
    import numpy as np
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = set(CountryTaxBenefitSystem().variables)
    y = lambda d: {k: {year: v} for k, v in d.items() if k in known}
    people, units, houses = {}, {}, {}
    for h, (region, o, a) in enumerate(homes):
        names = []
        for i, (f, m) in enumerate([owner(*x) for x in o] + [adult(*x, year) for x in a]):
            mine = [f"p{h}_{i}_{j}" for j in range(len(m))]
            for name, facts in zip(mine, m):
                people[name] = y(facts)
            units[f"b{h}_{i}"] = {"members": mine, **y(f)}
            names += mine
        houses[f"h{h}"] = {"members": names, **y({"region": region, "tenure_type": "OWNED_WITH_MORTGAGE", "council_tax": 1500})}
    sim = Simulation(situation=dict(people=people, benunits=units, households=houses), **({"reform": reform} if reform else {}))
    for v in order or []:
        if v in known:
            sim.calculate(v, year)
    return {v: np.asarray(sim.calculate(v, year)) for v in outputs if v in known}


def show(table):
    import pytest

    raw = json.dumps(table, separators=(",", ":"))
    blob = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    parts = [blob[i : i + 9000] for i in range(0, len(blob), 9000)]
    pytest.fail("\n".join(f"ZZ{i:02d}/{len(parts):02d}:{p}" for i, p in enumerate(parts)), pytrace=False)


def smi(r):
    return {k: [round(float(x), 2) for x in r[SMI + k]] for k in ("loan", "non_dependant_deductions") if SMI + k in r}


def digest(r):
    return {k: hashlib.sha256(r[k].tobytes()).hexdigest()[:16] + f" {float(r[k].sum())!r}" for k in OUT if k in r}


NAMED = {}
for region in ("SOUTH_EAST", "NORTHERN_IRELAND"):
    for debt in (26_000, 57_000, 200_000):
        for age in (24, 25):
            for kind in ("esaT", "esaF", "is", "jsa", "ctc", "uc0", "esaStay"):
                NAMED[f"{region} {debt} {age} {kind}"] = (region, [("Eend", debt)], [(kind, age)])
SPLIT = {
    "ESA+PC, esaF": ("SOUTH_EAST", [("Eend", 200_000), ("PC", 100_000)], [("esaF", 23)]),
    "ESA+UC, esaF": ("SOUTH_EAST", [("Eend", 200_000), ("UC", 100_000)], [("esaF", 23)]),
    "ESA+Esaved, esaF": ("SOUTH_EAST", [("Eend", 200_000), ("Esaved", 100_000)], [("esaF", 23)]),
    "ESA+IS, esaF esaT w40": ("NORTHERN_IRELAND", [("Eend", 100_000), ("IS", 200_000)], [("esaF", 23), ("esaT", 23), ("w40", 30)]),
    "PC only, esaF": ("SOUTH_EAST", [("PC", 100_000)], [("esaF", 23)]),
    "UC only, esaF": ("SOUTH_EAST", [("UC", 100_000)], [("esaF", 23)]),
    "Euc, esaF": ("SOUTH_EAST", [("Euc", 100_000)], [("esaF", 23)]),
    "couple Eend, esaF": ("WALES", [("EendC", 100_000)], [("esaF", 23)]),
    "Eend, is": ("SCOTLAND", [("Eend", 100_000)], [("is", 23)]),
    "two Eend, esaF uc0": ("SCOTLAND", [("Eend", 100_000), ("Eend", 50_000)], [("esaF", 23), ("uc0", 22)]),
}


def test_named():
    r = simulate(list(NAMED.values()), 2026, [SMI + "loan", SMI + "non_dependant_deductions", "universal_credit"])
    show({"kind": "named", "year": 2026, "uc": [round(float(x), 2) for x in r["universal_credit"]], **smi(r)})


def test_split_and_order():
    out = {}
    V = [SMI + "loan", SMI + "non_dependant_deductions"]
    both = simulate(list(SPLIT.values()), 2026, [*OUT, *V])
    out["together"] = smi(both)
    out["alone"] = {k: smi(simulate([h], 2026, V)) for k, h in SPLIT.items()}
    late = simulate(list(SPLIT.values()), 2026, [*OUT, *V], order=V)
    out["order_same"] = all((both[k] == late[k]).all() for k in both)
    n = len(both["universal_credit"])
    # The new reads asked for first, in both directions.
    late = simulate(list(SPLIT.values()), 2026, [*OUT, *V], order=["claims_uc_at_legacy_closure", *V, "claims_universal_credit"])
    out["order_same_closure_first"] = all((both[k] == late[k]).all() for k in both)
    show({"kind": "split", "year": 2026, "n": n, **out})


def test_reform_dates():
    """A later abolition date in Great Britain: 1 January 2028."""
    homes = [("SOUTH_EAST", [("Eend", 200_000)], [(k, 23)]) for k in ("esaF", "esaT", "none")]
    reform = {"gov.dwp.ESA.income.awards_payable.great_britain": {"2026-01-01.2027-12-31": 1}}
    out = {}
    for year in (2026, 2027):
        r = simulate(homes, year, [SMI + "loan", SMI + "non_dependant_deductions", "esa_income"], reform)
        out[year] = {**smi(r), "esa": [round(float(x), 2) for x in r["esa_income"]]}
    show({"kind": "reform", "year": 0, "out": out})


def _drawn(year):
    r = simulate(draw(year, 600), year, [*OUT, SMI + "loan", SMI + "non_dependant_deductions"])
    show({"kind": "drawn", "year": year, "digest": digest(r), **smi(r)})


def test_drawn_2025():
    _drawn(2025)


def test_drawn_2026():
    _drawn(2026)


def test_drawn_2027():
    _drawn(2027)


def test_no_mortgage():
    out = {}
    for year in (2025, 2026, 2027):
        r = simulate(draw(year, 200, False), year, [*OUT, SMI + "loan", SMI + "non_dependant_deductions"])
        out[year] = {"digest": digest(r), "loan": float(r[SMI + "loan"].sum()) if SMI + "loan" in r else None}
    show({"kind": "none", "year": 0, "out": out})


def test_adult_alone_draw():
    """The first 40 homes of 2026-27 one by one: same as all together?"""
    homes = draw(2026, 40)
    V = [SMI + "loan", SMI + "non_dependant_deductions"]
    show({"kind": "alone", "year": 2026, "alone": [smi(simulate([h], 2026, V)) for h in homes], "together": smi(simulate(homes, 2026, V))})
