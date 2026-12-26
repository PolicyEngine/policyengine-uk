"""Throwaway comparison on made-up households. Not for merging."""

import base64
import hashlib
import itertools
import json
import random
import zlib

import pytest

SMI = "support_for_mortgage_interest_"
OUT = (
    "universal_credit pension_credit housing_benefit income_support esa_income jsa_income "
    "child_benefit income_tax national_insurance household_market_income household_benefits "
    "household_net_income hbai_household_net_income gov_spending gov_balance household_tax "
    "council_tax_benefit winter_heating_payment warm_home_discount "
    "universal_credit_pre_benefit_cap housing_benefit_pre_benefit_cap pension_credit_income "
    "minimum_guarantee household_benefits_individual_non_dep_deduction claims_universal_credit"
).split()
V = [SMI + "loan", SMI + "non_dependant_deductions"]
NATIONS = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
AWARD = {"ESA": "esa_income_reported", "IS": "income_support_reported", "JSA": "jsa_income_reported"}
DIRECT = {"ESA": "claimant_or_partner_esa_income", "IS": "income_support", "JSA": "claimant_or_partner_jsa_income"}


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
        "employment_income": 0,
        "self_employment_income": 0,
        "weekly_hours": 0,
        "private_pension_income": 0,
        **k,
    }


def family(f, debt):
    """f: kind (UC PC ESA IS JSA none), claim, closure, months, age, couple (who
    reports: 0 none, 1 self, 2 partner), phase, earn, other, saved, study"""
    kind, claim, closure, months, age, couple, phase, earn, other, saved, study = f
    m = [
        person(
            age,
            smi_esa_assessment_phase=phase,
            employment_income=max(earn, 0),
            self_employment_income=min(earn, 0),
            weekly_hours=0 if earn <= 0 else 6 if earn < 5000 else 35,
            private_pension_income=other,
            is_in_full_time_education=study,
        )
    ]
    if couple:
        m.append(person(age - 1 if age < 60 else age + 1))
    if kind in AWARD:
        reporter = m[1] if couple == 2 else m[0]
        reporter[AWARD[kind]] = 5000
        reporter["esa_income_appointee_saving"] = saved
    b = {
        "would_claim_uc": claim,
        "would_claim_uc_at_legacy_closure": closure,
        "would_claim_pc": kind == "PC",
        "would_claim_housing_benefit": False,
        SMI + "loan_capital": debt,
        SMI + "months_on_benefit": months,
    }
    return b, m


def build(homes, year, direct, known, mortgage=True, bare=False):
    """homes: (region, [(family, debt)...], tenant)"""

    def y(d):
        return {k: {year: v} for k, v in d.items() if k in known}

    people, units, houses = {}, {}, {}
    for h, (region, fs, tenant) in enumerate(homes):
        names = []
        for i, (f, debt) in enumerate(fs):
            b, m = family(f, debt if mortgage else 0)
            if direct:
                for k, v in DIRECT.items():
                    b[v] = 5000 if f[0] == k else 0
                b["esa_income"] = b[DIRECT["ESA"]]
                b["jsa_income"] = b[DIRECT["JSA"]]
            if bare:
                b.pop("would_claim_uc"), b.pop("would_claim_uc_at_legacy_closure")
            mine = [f"p{h}_{i}_{j}" for j in range(len(m))]
            for n, facts in zip(mine, m):
                people[n] = y(facts)
            units[f"b{h}_{i}"] = {"members": mine, **y(b)}
            names += mine
        houses[f"h{h}"] = {
            "members": names,
            **y(
                {
                    "region": region,
                    "tenure_type": "RENT_PRIVATELY" if tenant else "OWNED_WITH_MORTGAGE",
                    "rent": 6000 if tenant else 0,
                    "council_tax": 1500,
                }
            ),
        }
    return dict(people=people, benunits=units, households=houses)


def simulate(homes, year, outputs, direct=False, reform=None, mortgage=True, bare=False):
    import numpy as np

    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = set(CountryTaxBenefitSystem().variables)
    situation = build(homes, year, direct, known, mortgage, bare)
    sim = Simulation(situation=situation, **({"reform": reform} if reform else {}))
    return {v: np.asarray(sim.calculate(v, year)) for v in outputs if v in known}


def show(table):
    raw = json.dumps(table, separators=(",", ":"))
    blob = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    parts = [blob[i : i + 9000] for i in range(0, len(blob), 9000)]
    pytest.fail("\n".join(f"ZZ{i:02d}/{len(parts):02d}:{p}" for i, p in enumerate(parts)), pytrace=False)


def table(kind, homes, year, direct=False, extra=(), **k):
    r = simulate(homes, year, [*V, *extra, "universal_credit"], direct, **k)
    return {
        "kind": kind,
        "year": year,
        "direct": direct,
        "loan": [round(float(x), 2) for x in r[V[0]]] if V[0] in r else None,
        "ded": [round(float(x), 2) for x in r[V[1]]] if V[1] in r else None,
        "uc": [round(float(x), 2) for x in r["universal_credit"]],
        "digest": {v: hashlib.sha256(r[v].tobytes()).hexdigest()[:16] for v in extra if v in r},
    }


def F(kind, claim=False, closure=True, months=12, age=50, couple=0, phase=False, earn=0, other=0, saved=False, study=False):
    return (kind, claim, closure, months, age, couple, phase, earn, other, saved, study)


def waits():
    return [
        (n, [(F(k, claim, closure, m, couple=c), d)], False)
        for n in ("SOUTH_EAST", "NORTHERN_IRELAND")
        for k in ("ESA", "IS", "JSA", "UC")
        for claim, closure in ([(True, True), (True, False), (False, True), (False, False)] if k != "UC" else [(True, True)])
        for m in (0, 1, 2, 5, 8, 12)
        for c in (0, 2)
        for d in (200_000,)
    ]


@pytest.mark.parametrize("year", [2019, 2022, 2023, 2024, 2025, 2026, 2027])
def test_waits(year):
    show({"kind": "waits", "year": year, "out": [table("waits", waits(), year, d) for d in (False, True)]})


def adults():
    owners = [F("PC", age=75), F("ESA", saved=True), F("ESA", closure=False), F("ESA")]
    return [
        (n, [(o, d), (F("ESA", claim, closure, age=g, phase=p, earn=e, other=x), 0)], False)
        for n in ("SOUTH_EAST", "NORTHERN_IRELAND")
        for o in owners
        for d in (15_000, 26_000, 100_000)
        for claim, closure in ((True, True), (False, True), (False, False))
        for g in (24, 25)
        for p in (True, False)
        for e, x in ((0, 0), (3000, 0), (0, 5000))
    ]


@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_adults(year):
    show({"kind": "adults", "year": year, "out": [table("adults", adults(), year, d) for d in (False, True)]})


def test_omitted_claims():
    """The claim flags aren't entered at all."""
    homes = [(n, [(F("ESA", months=m), 200_000)], False) for n in ("SOUTH_EAST", "NORTHERN_IRELAND") for m in (0, 1, 2, 5, 8, 12)]
    show({"kind": "omitted", "out": [table("omitted", homes, y, d, bare=True) for y in (2023, 2025, 2026) for d in (False, True)]})


def draw(year, n=70):
    rng = random.Random(f"z2-{year}")

    def debt():
        return rng.choice([0.01, 0.02, 1_000_000, 200_000, 200_000.01, 100_000, 26_000, *[round(10 ** rng.uniform(-2, 6), 2) for _ in range(4)], *[round(rng.uniform(5_000, 300_000), 2) for _ in range(7)]])

    def one(owner):
        kind = rng.choice(["UC", "UC", "PC", "PC", "IS", "JSA", "ESA", "ESA", "ESA"] if owner else ["UC", "ESA", "ESA", "ESA", "IS", "JSA", "none", "none", "PC"])
        age = rng.choice([68, 75, 80]) if kind == "PC" else rng.choice([28, 40, 50, 60]) if owner else rng.choice([18, 19, 22, 24, 24, 25, 30])
        claim = kind == "UC" or (kind in AWARD and rng.random() < 0.35)
        return F(
            kind,
            claim,
            rng.random() < 0.6,
            rng.choice([12] * 4 + [0, 1.5, 4, 8.25, 9]) if owner else 12,
            age,
            rng.choice([0, 0, 1, 2]),
            rng.random() < 0.5,
            rng.choice([0, 0, 0, 0, 3000, 9000, 40_000, -1500]) if not owner else rng.choice([0, 0, 0, 0, 0, 3000, -1500]),
            rng.choice([0, 0, 0, 0, 5000]) if not owner else 0,
            kind == "ESA" and rng.random() < 0.15,
            rng.random() < 0.12 and not owner,
        )

    homes = []
    for _ in range(n):
        fs = [(one(True), debt())]
        if rng.random() < 0.25:
            fs.append((one(True), debt()))
        fs += [(one(False), 0) for _ in range(rng.choice([0, 1, 1, 2]))]
        homes.append((rng.choice(NATIONS), fs, rng.random() < 0.08))
    return homes


@pytest.mark.parametrize("first", range(2015, 2031, 2))
def test_drawn(first):
    show({"kind": "drawn", "year": first, "out": [drawn(first), drawn(first + 1)]})


def drawn(year):
    a = table("drawn", draw(year), year, False, OUT)
    a["entered"] = table("drawn", draw(year), year, True, OUT)
    r = simulate(draw(year), year, [*V, *OUT], mortgage=False)
    a["plain"] = {v: hashlib.sha256(r[v].tobytes()).hexdigest()[:16] for v in OUT}
    a["plain_loan"] = float(r[V[0]].sum()) if V[0] in r else None
    return a


@pytest.mark.parametrize("year", [2016, 2023, 2026, 2027])
def test_every_variable(year):
    """Every variable that main has, in homes that enter no mortgage."""
    import numpy as np

    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = set(CountryTaxBenefitSystem().variables)
    sim, out = Simulation(situation=build(draw(year), year, False, known, False)), {}
    for v in sorted(known):
        if v.startswith("support_for_mortgage") or v == "smi_esa_assessment_phase":
            continue
        try:
            a = np.asarray(sim.calculate(v, year))
            out[v] = hashlib.sha256(a.tobytes() if a.dtype != object else repr(a.tolist()).encode()).hexdigest()[:8]
        except Exception as e:
            out[v] = type(e).__name__
    show({"kind": "every", "year": year, "out": out})


REFORMS = {
    "gb closes 1 Jan 2028": {"gov.dwp.ESA.income.awards_payable.great_britain": {"2026-07-01.2027-12-31": 1}},
    "older wait 13 weeks": {"gov.dwp.support_for_mortgage_interest.qualifying_period.legacy_benefits": {"2018-04-06.2040-12-31": 13}},
    "UC wait 1 month": {"gov.dwp.support_for_mortgage_interest.qualifying_period.universal_credit": {"2018-04-06.2040-12-31": 1}},
    "rate 5%": {"gov.dwp.support_for_mortgage_interest.standard_interest_rate": {"2018-04-06.2040-12-31": 0.05}},
}


def test_reform():
    show({"kind": "reform", "out": [reformed(name) for name in REFORMS]})


def reformed(name):
    out = []
    for year in (2025, 2026, 2027):
        try:
            out.append(table("reform", waits(), year, False, reform=REFORMS[name]))
        except Exception as e:
            out.append(repr(e)[:200])
    return {"name": name, "out": out}
