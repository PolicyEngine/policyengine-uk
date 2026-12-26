"""Throwaway comparison on made-up households. Not for merging."""

import base64
import json
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SMI = "support_for_mortgage_interest_"
KNOWN = set(CountryTaxBenefitSystem().variables)
OUT = (
    "universal_credit pension_credit housing_benefit income_support esa_income jsa_income "
    "child_benefit income_tax national_insurance household_market_income household_benefits "
    "household_net_income hbai_household_net_income gov_spending gov_balance household_tax "
    "council_tax_benefit winter_heating_payment warm_home_discount"
).split()
SMIOUT = [SMI + "loan", SMI + "non_dependant_deductions", SMI + "eligible"]


def simulate(homes, year, outputs, reform=None):
    """homes: list of {family: [(person facts...)], ...}"""
    people, units, houses = {}, {}, {}
    for h, home in enumerate(homes):
        inside = []
        for f, (family, members) in enumerate(home["families"]):
            names = []
            for i, facts in enumerate(members):
                n = f"p{h}_{f}_{i}"
                people[n] = {k: {year: v} for k, v in facts.items() if k in KNOWN}
                names.append(n)
            inside += names
            units[f"b{h}_{f}"] = {
                "members": names,
                **{k: {year: v} for k, v in family.items() if k in KNOWN},
            }
        houses[f"h{h}"] = {
            "members": inside,
            **{k: {year: v} for k, v in home["house"].items()},
        }
    sim = Simulation(
        situation=dict(people=people, benunits=units, households=houses),
        **({"reform": reform} if reform else {}),
    )
    system = sim.tax_benefit_system
    result = {}
    for v in outputs:
        if v not in system.variables:
            continue
        entity = system.variables[v].entity.key
        a = np.asarray(sim.calculate(v, year), float)
        result[v] = [entity, [round(float(x), 2) for x in a]]
    return result


def show(table):
    raw = json.dumps(table, separators=(",", ":"))
    blob = base64.b64encode(zlib.compress(raw.encode(), 9)).decode()
    parts = [blob[i : i + 6000] for i in range(0, len(blob), 6000)]
    pytest.fail(
        "\n".join(f"ZZ{i:02d}/{len(parts):02d}:{p}" for i, p in enumerate(parts)),
        pytrace=False,
    )


NEUTRAL = {
    "is_in_full_time_education": False,
    "current_education": "NOT_IN_EDUCATION",
    "smi_esa_assessment_phase": False,
    "esa_includes_support_component": False,
    "esa_income_reported": 0,
    "jsa_income_reported": 0,
    "income_support_reported": 0,
    "weekly_hours": 0,
    "employment_income": 0,
    "private_pension_income": 0,
}


def matrix(year):
    """(name, owner benefit, own family?, adult facts, adult family, charge per week)"""
    low, bands = {
        2025: (19.65, [(183, 45.15), (577, 126.65)]),
        2026: (20.40, [(192, 46.85), (279, 64.35), (365, 105.20), (485, 119.85), (605, 131.45)]),
    }[year]

    def work(pay, hours=35):
        week = pay / 52
        amount = low
        for edge, x in bands:
            if hours >= 16 and week >= edge:
                amount = x
        return amount

    pays = [0, 9_000, 9_984, 35_000] if year == 2026 else [0, 9_000, 35_000]
    cases = []
    for age in [17, 18, 19, 22, 24, 25, 30, 64]:
        for ft in [True, False, None]:
            for enrolled in ["TERTIARY", "NOT_IN_EDUCATION", None]:
                for pay in pays:
                    facts = {"age": age, "employment_income": pay, "weekly_hours": 35 if pay else 0}
                    if ft is not None:
                        facts["is_in_full_time_education"] = ft
                    if enrolled:
                        facts["current_education"] = enrolled
                    due = 0 if age < 18 or ft else work(pay)
                    cases.append((f"study ft={ft} {enrolled} {age} {pay}", facts, {}, due))
        if age < 18 or age > 60:
            continue
        for phase in [True, False, None]:
            for support in [True, False]:
                if phase and support:
                    continue
                facts = {
                    "age": age,
                    "esa_income_reported": 3700,
                    "esa_includes_support_component": support,
                }
                if phase is not None:
                    facts["smi_esa_assessment_phase"] = phase
                cases.append(
                    (
                        f"esa phase={phase} support={support} {age}",
                        facts,
                        {"claimant_or_partner_esa_income": 3700, "esa_income": 3700},
                        0 if phase and age < 25 else low,
                    )
                )
        # A phase entered for someone who has no award exempts nobody.
        cases.append((f"phase, no award {age}", {"age": age, "smi_esa_assessment_phase": True}, {}, low))
    cases.append(("pensioner 78", {"age": 78}, {"pension_credit": 3000, "would_claim_pc": True}, 0))
    return cases


@pytest.mark.parametrize("year", [2025, 2026])
@pytest.mark.parametrize("own", [False, True], ids=["apart", "same family"])
def test_matrix(year, own):
    groups = {}
    awards = {
        "PC": {},
        "IS": {"income_support": 4000},
        "JSA": {"claimant_or_partner_jsa_income": 4000},
        "ESA": {"claimant_or_partner_esa_income": 4000},
    }
    for name, facts, family, due in matrix(year):
        if own and (family or facts["age"] < 18):
            continue
        for benefit, award in awards.items():
            key = (benefit, tuple(sorted(facts)), tuple(sorted(family)))
            groups.setdefault(key, []).append((name, benefit, award, facts, family, due))
    bad, n = [], 0
    for key, cases in groups.items():
        homes = []
        for name, benefit, award, facts, family, due in cases:
            owner = {"age": 75 if benefit == "PC" else 50}
            for k in facts:
                if k in NEUTRAL:
                    owner[k] = NEUTRAL[k]
            if own:
                owner["is_claimant_or_partner"] = True
                facts = {**facts, "is_claimant_or_partner": False}
            base = {
                "would_claim_uc": False,
                "would_claim_pc": benefit == "PC",
                "would_claim_housing_benefit": False,
                SMI + "loan_capital": 90_000,
                **award,
            }
            homes.append(
                {
                    "families": [(base, [owner, facts])]
                    if own
                    else [
                        (base, [owner]),
                        (
                            {
                                "would_claim_uc": False,
                                "would_claim_pc": False,
                                "would_claim_housing_benefit": False,
                                SMI + "loan_capital": 0,
                                **{k: 0 for k in award},
                                **family,
                            },
                            [facts],
                        ),
                    ],
                    "house": {"region": "SOUTH_EAST", "tenure_type": "OWNED_WITH_MORTGAGE"},
                }
            )
        # Families without an award of their own read nil where another has one.
        r = simulate(homes, year, SMIOUT)
        step = 1 if own else 2
        loan, ded = (r[SMI + k][1][::step] for k in ("loan", "non_dependant_deductions"))
        for (name, benefit, award, facts, family, due), a, d in zip(cases, loan, ded):
            n += 1
            right = max(0, round(90_000 * 0.0366 - 52 * due, 2))
            short_year = benefit == "ESA" and year == 2026
            if abs(d - 52 * due) > 0.02 or (not short_year and abs(a - right) > 0.02):
                bad.append([name, benefit, a, right, d, round(52 * due, 2)])
    show({"kind": "matrix", "year": year, "own": own, "n": n, "bad": len(bad), "rows": bad[:260]})


def draw(rng, year, omit):
    """omit: leave out study and assessment entries in this whole simulation."""
    benefit = rng.choice(["UC", "UC", "PC", "PC", "PC", "IS", "JSA", "ESA", "none"])
    couple = rng.random() < 0.4
    old = benefit == "PC"
    owner_age = rng.randrange(67, 92) if old else rng.randrange(24, 62)

    def adult(age, kind):
        p = {**NEUTRAL, "age": age, "self_employment_income": 0, "is_claimant_or_partner": True}
        if kind == "worker":
            p.update(weekly_hours=rng.choice([10, 15, 16, 35]), employment_income=rng.choice([5_000, 9_516, 9_984, 14_508, 22_000, 31_460, 48_000]))
        if kind in ("ftstudent", "ptstudent"):
            p.update(is_in_full_time_education=kind == "ftstudent", current_education="TERTIARY")
            if rng.random() < 0.6:
                p.update(weekly_hours=rng.choice([12, 20, 35]), employment_income=rng.choice([6_000, 12_000, 25_000, 36_000]))
        if kind == "loss":
            p.update(self_employment_income=-rng.randrange(1_000, 20_000), weekly_hours=30)
        if kind in ("assessed", "wrag", "support"):
            p.update(esa_income_reported=3_800, smi_esa_assessment_phase=kind == "assessed", esa_includes_support_component=kind == "support")
        if kind == "pensioner":
            p.update(private_pension_income=rng.choice([0, 5_000, 20_000]))
        if omit:
            for k in ("is_in_full_time_education", "current_education", "smi_esa_assessment_phase"):
                p.pop(k)
        return p

    kinds = ["worker", "worker", "ftstudent", "ptstudent", "ptstudent", "loss", "assessed", "wrag", "support", "idle"]
    label = [benefit]
    owners = [adult(owner_age, rng.choice(["idle", "idle", "loss", "worker"]) if not old else "pensioner")]
    if couple:
        owners.append(adult(max(18, owner_age + rng.randrange(-4, 5)), "pensioner" if old else rng.choice(["idle", "worker"])))
    if not old and rng.random() < 0.35:
        for _ in range(rng.randrange(1, 4)):
            c = adult(rng.randrange(0, 16), "idle")
            c["is_claimant_or_partner"] = False
            owners.append(c)
    if rng.random() < 0.3:
        kind = rng.choice(kinds[:6])
        c = adult(rng.choice([18, 19, 20, 24, 27]), kind)
        c["is_claimant_or_partner"] = False
        owners.append(c)
        label.append("own:" + kind)
    base = {
        "would_claim_uc": benefit == "UC",
        "would_claim_pc": old,
        "would_claim_housing_benefit": rng.random() < 0.3,
        "income_support": 4000 if benefit == "IS" else 0,
        "claimant_or_partner_jsa_income": 4000 if benefit == "JSA" else 0,
        "claimant_or_partner_esa_income": 4000 if benefit == "ESA" else 0,
        "esa_income": 4000 if benefit == "ESA" else 0,
        SMI + "loan_capital": rng.choice([0, 30_000, 78_000, 100_000, 160_000, 200_000, 260_000]),
        SMI + "months_on_benefit": rng.choice([12, 12, 0, 5]),
        SMI + "insurance_payments": rng.choice([0, 0, 0, 500]),
    }
    families = [(base, owners)]
    for _ in range(rng.choice([0, 1, 1, 1, 2])):
        kind = rng.choice([*kinds, "pensioner"])
        age = rng.randrange(68, 90) if kind == "pensioner" else rng.choice([18, 19, 21, 23, 24, 25, 33, 50])
        members = [adult(age, kind)]
        if rng.random() < 0.25:
            members.append(adult(age, rng.choice(["idle", "worker"])))
        award = 3_800 if kind in ("assessed", "wrag", "support") else 0
        families.append(
            (
                {
                    "would_claim_uc": rng.random() < 0.4 and not award,
                    "would_claim_pc": kind == "pensioner" and rng.random() < 0.5,
                    "would_claim_housing_benefit": False,
                    "income_support": 0,
                    "claimant_or_partner_jsa_income": 0,
                    "claimant_or_partner_esa_income": award,
                    "esa_income": award,
                    SMI + "loan_capital": rng.choice([0, 0, 0, 0, 0, 50_000]),
                    SMI + "months_on_benefit": 12,
                    SMI + "insurance_payments": 0,
                },
                members,
            )
        )
        label.append(kind + str(age))
    region = rng.choice(["LONDON", "NORTH_EAST", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
    return {
        "families": families,
        "house": {
            "region": region,
            "tenure_type": rng.choice(["OWNED_WITH_MORTGAGE"] * 5 + ["RENT_FROM_COUNCIL"]),
            "rent": rng.choice([0, 0, 0, 0, 0, 5_200]),
            "council_tax": 1_500,
        },
        "label": " ".join([region[:3], *label] + (["omitted"] if omit else [])),
    }


@pytest.mark.parametrize("years", [(2015, 2017, 2018, 2019), (2020, 2021, 2022, 2023), (2024, 2025, 2026), (2026, 2027, 2028, 2030)], ids=str)
@pytest.mark.parametrize("omit", [False, True], ids=["entered", "omitted"])
def test_draw(years, omit):
    table = {}
    for year in years:
        rng = random.Random(f"{year}-{omit}-g")
        homes = [draw(rng, year, omit) for _ in range(40 if not omit else 20)]
        r = simulate(homes, year, OUT + SMIOUT)
        table[year] = {"labels": [h["label"] for h in homes], "sizes": [len(h["families"]) for h in homes], "out": r}
    show({"kind": "draw", "omit": omit, "table": table})


def test_reform():
    rng = random.Random("reform-g")
    homes = [draw(rng, 2026, False) for _ in range(40)]
    reform = {"gov.dwp.housing_benefit.non_dep_deduction.income_related_benefit_age_limit": {"2026-01-01.2030-12-31": 35}}
    r = simulate(homes, 2026, OUT + SMIOUT, reform)
    show({"kind": "reform", "omit": False, "table": {"2026r": {"labels": [h["label"] for h in homes], "sizes": [len(h["families"]) for h in homes], "out": r}}})


def test_named():
    """Households of the description and the review, and part-year facts."""
    rows = {}

    def home(name, year, owner_family, owner, others, **house):
        h = {"families": [(owner_family, owner), *others], "house": {"region": "SOUTH_EAST", "tenure_type": "OWNED_WITH_MORTGAGE", **house}}
        try:
            r = simulate([h], year, SMIOUT[:2] + ["household_net_income", "universal_credit"])
            rows[name] = {k.replace(SMI, ""): v[1] for k, v in r.items()}
        except Exception as e:
            rows[name] = repr(e)[:200]

    C = SMI + "loan_capital"
    pc = {"would_claim_pc": True, C: 78_000}
    w = {"weekly_hours": 35}
    home("ft 35000", 2026, pc, [{"age": 75}], [({}, [{"age": 24, "employment_income": 35_000, **w, "is_in_full_time_education": True, "current_education": "TERTIARY"}])])
    home("pt 35000", 2026, pc, [{"age": 75}], [({}, [{"age": 24, "employment_income": 35_000, **w, "is_in_full_time_education": False, "current_education": "TERTIARY"}])])
    home("pt 9000", 2026, pc, [{"age": 75}], [({}, [{"age": 24, "employment_income": 9_000, **w, "current_education": "TERTIARY"}])])
    home("pt 11000", 2026, pc, [{"age": 75}], [({}, [{"age": 24, "employment_income": 11_000, **w, "current_education": "TERTIARY"}])])
    for age in (18, 19):
        home(f"leaver {age} apart", 2026, pc, [{"age": 75}], [({}, [{"age": age, "employment_income": 35_000, **w}])])
        home(f"leaver {age} same family", 2026, pc, [{"age": 75}, {"age": age, "employment_income": 35_000, **w}], [])
        for level in ("UPPER_SECONDARY", "POST_SECONDARY", "TERTIARY", None):
            entry = {} if level is None else {"current_education": level}
            home(f"at school {age} {level} same family", 2026, pc, [{"age": 75, **({} if level is None else {"current_education": "NOT_IN_EDUCATION"})}, {"age": age, **entry}], [])
            home(f"at school {age} {level} IS parent", 2025, {"income_support": 4000, C: 78_000}, [{"age": 45, **({} if level is None else {"current_education": "NOT_IN_EDUCATION"})}, {"age": age, **entry}], [])
    esa = {"claimant_or_partner_esa_income": 3700, "esa_income": 3700}
    for phase in (True, False, None):
        entry = {} if phase is None else {"smi_esa_assessment_phase": phase}
        home(f"IS 26000, 23 on ESA phase {phase}", 2025, {"income_support": 4000, C: 26_000}, [{"age": 50}], [(esa, [{"age": 23, "esa_income_reported": 3700, "esa_includes_support_component": False, **entry}])])
        home(f"PC 78000, 23 on ESA phase {phase}", 2025, pc, [{"age": 75}], [(esa, [{"age": 23, "esa_income_reported": 3700, "esa_includes_support_component": False, **entry}])])
        home(f"own report only, phase {phase}", 2025, pc, [{"age": 75}], [({}, [{"age": 23, "esa_income_reported": 3700, "esa_includes_support_component": False, **entry}])])
        home(f"same family, own report, phase {phase}", 2025, pc, [{"age": 75, "is_claimant_or_partner": True}, {"age": 23, "is_claimant_or_partner": False, "esa_income_reported": 3700, **entry}], [])
    home("operations 2025", 2025, {"income_support": 4000, C: 200_000}, [{"age": 50}], [({}, [{"age": 30, "employment_income": 40_000, **w, "is_away_on_armed_forces_operations": True}])])
    home("operations 2026", 2026, {"income_support": 4000, C: 200_000}, [{"age": 50}], [({}, [{"age": 30, "employment_income": 40_000, **w, "is_away_on_armed_forces_operations": True}])])
    home("operations ESA 2026", 2026, {"claimant_or_partner_esa_income": 4000, C: 200_000}, [{"age": 50}], [({}, [{"age": 30, "employment_income": 40_000, **w, "is_away_on_armed_forces_operations": True}])])
    home("sister 78 pension 20000", 2026, {"would_claim_pc": True, C: 100_000}, [{"age": 75}], [({}, [{"age": 78, "private_pension_income": 20_000}])])
    home("UC 120000 new", 2026, {"would_claim_uc": True, C: 120_000, SMI + "months_on_benefit": 0}, [{"age": 40}], [])
    home("UC earns 6000", 2026, {"would_claim_uc": True, C: 120_000}, [{"age": 40, "employment_income": 6_000}], [])
    home("no debt", 2026, {"would_claim_uc": True}, [{"age": 40}], [])
    home("mortgage_debt only", 2026, {"would_claim_uc": True}, [{"age": 40}], [], mortgage_debt=120_000)
    home("son co-owner in own unit", 2026, {"income_support": 4000, C: 200_000}, [{"age": 60}], [({C: 100_000}, [{"age": 30, "employment_income": 40_000, **w}])])
    home("son in mother's unit", 2026, {"income_support": 4000, C: 200_000}, [{"age": 60}, {"age": 30, "employment_income": 40_000, **w}], [])
    home("insurance UC 305", 2025, {"would_claim_uc": True, C: 100_000, SMI + "insurance_payments": 305}, [{"age": 40}], [])
    home("insurance ESA 70.38", 2025, {"claimant_or_partner_esa_income": 4000, C: 100_000, SMI + "insurance_payments": 70.38}, [{"age": 40}], [])
    show({"kind": "named", "rows": rows})
