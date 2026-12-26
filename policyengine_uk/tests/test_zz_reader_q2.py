"""Throwaway comparison on made-up households. Not for merging."""

import base64
import hashlib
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
NATIONS = ["SOUTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]
OWNERS = ["UC", "UCearn", "PC", "PC", "IS", "ISc", "JSA", "JSAc", "ESA", "ESA", "ESA", "ESAc", "ESAs"]
ADULTS = (
    "esaT esaF esaF esaTstay esaFstay esaTearn is jsa ctc wtc ctcesa isesa isstay uc0 ucPT w9 w40 ft40 none"
).split()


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
        "working_tax_credit_reported": 0,
        "employment_income": 0,
        "weekly_hours": 0,
        **k,
    }


def unit(debt=0, months=12, **k):
    return {
        "would_claim_uc": False,
        "would_claim_uc_at_legacy_closure": True,
        "would_claim_pc": False,
        "would_claim_housing_benefit": False,
        "income_support": 0,
        "claimant_or_partner_jsa_income": 0,
        SMI + "loan_capital": debt,
        SMI + "months_on_benefit": months,
        **k,
    }


def owner(kind, debt, months, couple, open_):
    m = [person(75 if kind == "PC" else 50)]
    claims = kind.endswith("c")
    k = kind.rstrip("c")
    f = unit(debt, months, would_claim_uc_at_legacy_closure=claims or k in ("UC", "PC"))
    if k in ("ESA", "ESAs"):
        m[0].update(esa_income_reported=9000, esa_income_appointee_saving=k == "ESAs")
    if k == "IS":
        m[0].update(income_support_reported=4000)
        f.update(income_support=4000 if open_ else 0)
    if k == "JSA":
        m[0].update(jsa_income_reported=4000)
        f.update(claimant_or_partner_jsa_income=4000 if open_ else 0)
    if k == "UCearn":
        m[0].update(employment_income=6000, weekly_hours=10)
    if k in ("UC", "UCearn"):
        f.update(would_claim_uc=True)
    if k == "PC":
        f.update(would_claim_pc=True)
    if couple and k != "PC":
        m.append(person(47))
    return f, m


def adult(kind, age, open_):
    p, f = person(age), unit(would_claim_uc_at_legacy_closure="stay" not in kind)
    if "esa" in kind:
        p.update(esa_income_reported=3700, smi_esa_assessment_phase=kind.startswith("esaT"))
    if kind == "esaTearn":
        p.update(employment_income=3000, weekly_hours=6)
    if kind.startswith("is"):
        p.update(income_support_reported=3700)
        f.update(income_support=3700 if open_ else 0)
    if kind == "jsa":
        p.update(jsa_income_reported=3700)
        f.update(claimant_or_partner_jsa_income=3700 if open_ else 0)
    if kind.startswith("ctc"):
        p.update(child_tax_credit_reported=3000)
    if kind == "wtc":
        p.update(working_tax_credit_reported=2000)
    if kind in ("uc0", "ucPT"):
        f.update(would_claim_uc=True)
    if kind == "ucPT":
        p.update(employment_income=3000, weekly_hours=6)
    if kind == "w9":
        p.update(employment_income=9000, weekly_hours=35)
    if kind in ("w40", "ft40"):
        p.update(employment_income=40_000, weekly_hours=35, is_in_full_time_education=kind == "ft40")
    return f, [p]


def draw(year, n=63):
    """(region, [(owner, debt, months, couple)], [(adult, age)], tenant)"""
    rng = random.Random(f"q2-{year}")
    homes = []
    for _ in range(n):

        def debt():
            return rng.choice([0.01, 0.02, 1_000_000, 200_000, 100_000, 26_000, *[round(10 ** rng.uniform(-2, 6), 2) for _ in range(4)], *[round(rng.uniform(5_000, 300_000), 2) for _ in range(6)]])

        def one(kinds):
            return (rng.choice(kinds), debt(), rng.choice([12] * 6 + [0, 5, 8.5]), rng.random() < 0.3)

        o = [one(OWNERS)]
        if rng.random() < 0.3:
            o.append(one(OWNERS))
        a = [(rng.choice(ADULTS), rng.choice([18, 19, 21, 23, 24, 25, 27, 30])) for _ in range(rng.choice([0, 1, 1, 2, 3]))]
        homes.append((rng.choice(NATIONS), o, a, rng.random() < 0.1))
    return homes


def build(homes, year, mortgage=True, open_=None):
    from policyengine_uk import CountryTaxBenefitSystem

    known = set(CountryTaxBenefitSystem().variables)
    open_ = year <= 2025 if open_ is None else open_

    def y(d):
        return {k: {year: v} for k, v in d.items() if k in known}

    people, units, houses = {}, {}, {}
    for h, (region, o, a, tenant) in enumerate(homes):
        names = []
        for i, (f, m) in enumerate([owner(*x, open_) for x in o] + [adult(*x, open_) for x in a]):
            if tenant or not mortgage:
                f[SMI + "loan_capital"] = 0
            mine = [f"p{h}_{i}_{j}" for j in range(len(m))]
            for name, facts in zip(mine, m):
                people[name] = y(facts)
            units[f"b{h}_{i}"] = {"members": mine, **y(f)}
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
    return dict(people=people, benunits=units, households=houses), known


def simulate(homes, year, outputs, reform=None, mortgage=True, open_=None):
    import numpy as np

    from policyengine_uk import Simulation

    situation, known = build(homes, year, mortgage, open_)
    sim = Simulation(situation=situation, **({"reform": reform} if reform else {}))
    return {v: np.asarray(sim.calculate(v, year)) for v in outputs if v in known}


def show(table):
    raw = json.dumps(table, separators=(",", ":"))
    blob = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    parts = [blob[i : i + 9000] for i in range(0, len(blob), 9000)]
    pytest.fail("\n".join(f"ZZ{i:02d}/{len(parts):02d}:{p}" for i, p in enumerate(parts)), pytrace=False)


V = [SMI + "loan", SMI + "non_dependant_deductions"]


def smi(r):
    return {k: [round(float(x), 2) for x in r[SMI + k]] for k in ("loan", "non_dependant_deductions") if SMI + k in r}


def digest(r):
    return {k: hashlib.sha256(r[k].tobytes()).hexdigest()[:16] for k in r if not k.startswith(SMI)}


def rates(year):
    from policyengine_uk import CountryTaxBenefitSystem

    p = CountryTaxBenefitSystem().parameters(year).gov.dwp.housing_benefit.non_dep_deduction.amount
    return [[float(x) for x in p.thresholds], [float(x) for x in p.amounts]]


CLOSED = "is jsa ctc wtc ctcesa isesa".split()
SECOND = [None, ("w40", 30), ("esaF", 23), ("uc0", 22)]


def closed(year):
    return [
        (n, [(o, d, 12, False)], [(k, g), *([s] if s else [])], False)
        for n in NATIONS
        for o in ("ESA", "PC")
        for d in (26_000, 57_000, 200_000)
        for k in CLOSED
        for g in (24, 25)
        for s in SECOND
    ]


@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_closed(year):
    r = simulate(closed(year), year, [*V, *OUT])
    show({"kind": "closed", "year": year, "rates": rates(year), "digest": digest(r), **smi(r)})


@pytest.mark.parametrize("year", range(2015, 2031))
def test_drawn(year):
    r = simulate(draw(year), year, [*V, *OUT])
    n = simulate(draw(year), year, [*V, *OUT], mortgage=False)
    show({"kind": "drawn", "year": year, "rates": rates(year), "digest": digest(r), "plain": digest(n), "plain_loan": float(n[V[0]].sum()) if V[0] in n else None, **smi(r)})


@pytest.mark.parametrize("year", [2018, 2026])
def test_every_variable(year):
    """Every variable that main has, without a mortgage."""
    import numpy as np

    from policyengine_uk import Simulation

    situation, known = build(draw(year), year, False)
    sim, out = Simulation(situation=situation), {}
    for v in sorted(known):
        if v.startswith("support_for_mortgage") or v == "smi_esa_assessment_phase":
            continue
        try:
            a = np.asarray(sim.calculate(v, year))
            out[v] = hashlib.sha256(a.tobytes() if a.dtype != object else repr(a.tolist()).encode()).hexdigest()[:8]
        except Exception as e:
            out[v] = type(e).__name__
    show({"kind": "every", "year": year, "out": out})


SUSPECT = (
    [(n, [(o, d, 12, False)], [("esaTstay", g)], False) for n in ("SOUTH_EAST", "NORTHERN_IRELAND") for o in ("PC", "ESAs", "ESA") for d in (15_000, 26_000, 57_000, 100_000) for g in (24, 25)]
    + [(n, [("ESAc", 200_000, m, False)], [], False) for n in ("SOUTH_EAST", "NORTHERN_IRELAND") for m in (0, 1, 2, 3, 5, 8, 12)]
    + [(n, [(o, d, 12, False)], [("esaTearn", 24)], False) for n in ("SOUTH_EAST", "NORTHERN_IRELAND") for o in ("PC", "ESA") for d in (26_000, 100_000)]
)


def test_suspect():
    r = simulate(SUSPECT, 2026, [*V, "universal_credit", "esa_income", "pension_credit"])
    show({"kind": "suspect", "year": 2026, "rates": rates(2026), "uc": [round(float(x), 2) for x in r["universal_credit"]], "esa": [round(float(x), 2) for x in r["esa_income"]], "pc": [round(float(x), 2) for x in r["pension_credit"]], **smi(r)})


DATES = {
    "2026-04-05": {"2026-04-05.2026-07-01": 0},
    "2026-04-06": {"2026-04-06.2026-07-01": 0},
    "2026-04-07": {"2026-04-07.2026-07-01": 0},
    "2027-04-05": {"2026-07-01.2027-04-04": 1},
    "2027-04-06": {"2026-07-01.2027-04-05": 1},
    "2027-04-07": {"2026-07-01.2027-04-06": 1},
    "2028-01-01": {"2026-07-01.2027-12-31": 1},
}
MOVED = [("SOUTH_EAST", [("ESA", d, 12, False)], a, False) for d in (26_000, 200_000) for a in ([], [("esaF", 24)], [("esaT", 24)], [("ctc", 24)], [("is", 24)], [("esaFstay", 24)], [("esaF", 25)])]


@pytest.mark.parametrize("day", DATES)
def test_moved_date(day):
    out = {}
    for year in (2025, 2026, 2027):
        r = simulate(MOVED, year, [*V, "esa_income_payable_share"], {"gov.dwp.ESA.income.awards_payable.great_britain": DATES[day]})
        out[year] = {**smi(r), "share": sorted({float(x) for x in r["esa_income_payable_share"]})}
    show({"kind": "moved", "year": day, "out": out, "rates": {y: rates(y) for y in (2025, 2026, 2027)}})


@pytest.mark.parametrize("last", ["2027-04-04", "2027-04-05", "2027-04-06"])
def test_moved_income_support(last):
    """Income Support stays open until this day."""
    out = {}
    homes = [("SOUTH_EAST", [("ESA", d, 12, False)], [(k, 24)], False) for d in (26_000, 200_000) for k in ("is", "isstay", "isesa")]
    for year in (2026, 2027):
        r = simulate(homes, year, V, {"gov.dwp.income_support.active": {f"2026-04-01.{last}": True}}, open_=year == 2026)
        out[year] = smi(r)
    show({"kind": "moved_is", "year": last, "out": out})
