"""Throwaway: draws made-up homes and prints their results. Red on purpose."""

import base64
import json
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

SEED = 3575228
HAS_CHANGE = "esa_contrib_use_assessed_award" in system.variables
NATIONS = ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND")
RATES = {
    2015: (73.10, 57.90, 36.20, 36.20, 29.05),
    2016: (73.10, 57.90, 36.20, 36.20, 29.05),
    2017: (73.10, 57.90, 36.20, 36.55, 0),
    2018: (73.10, 57.90, 37.65, 37.65, 0),
    2019: (73.10, 57.90, 38.55, 38.55, 0),
    2020: (74.35, 58.90, 39.20, 39.20, 0),
    2021: (74.70, 59.20, 39.40, 39.40, 0),
    2022: (77.00, 61.05, 40.60, 40.60, 0),
    2023: (84.80, 67.20, 44.70, 44.70, 0),
    2024: (90.50, 71.70, 47.70, 47.70, 0),
    2025: (92.05, 72.90, 48.50, 48.50, 0),
    2026: (95.55, 75.65, 50.35, 50.35, 0),
}
HOUSEHOLD = """esa_contrib esa income_tax universal_credit uc_LCWRA_element uc_LCW_element
uc_carer_element uc_unearned_income uc_work_allowance uc_benefit_cap_reduction
is_uc_eligible claims_universal_credit housing_benefit housing_benefit_applicable_amount
housing_benefit_applicable_income council_tax_reduction
council_tax_reduction_working_age_applicable_amount
council_tax_reduction_working_age_applicable_income
council_tax_reduction_working_age_personal_allowance
council_tax_reduction_working_age_adult_premiums
council_tax_reduction_working_age_has_universal_credit
council_tax_reduction_devolved_working_age tax_credits_current_year_income
tax_credits_relevant_income working_tax_credit child_tax_credit child_benefit
income_support pension_credit carers_allowance winter_heating_payment
scottish_child_payment best_start_foods tax_free_childcare student_loan_repayment
household_benefits household_tax household_net_income""".split()
PEOPLE = """esa_contrib is_disabled_for_benefits uc_limited_capability_for_WRA
uc_limited_capability_for_work has_own_esa_award social_security_income""".split()


def hand_award(p, year):
    """The year's award by law, for a complete year with the conditions met:
    Welfare Reform Act 2007 s. 2, SI 2013/379 regs 4, 62 and 67."""
    main, young, new, saved, work = RATES[year]
    s, w, a = p["s"], p["w"], p["a"]
    if not p["met"] or s < 0 or w < 0 or (s > 0 and w > 0):
        return None
    group = s + w
    if not ((a == 0 and group >= 52) or (a == 13 and group >= 39) or (a >= 52 and not group)):
        return None
    a = min(a, 52)
    group = 52 - a if group else 0
    pence = max(0, round(100 * (p["weekly"] or 0)) - 8500) // 2
    support = new if a else saved
    rate = main + (support if s else work)
    phase = young if p["age"] < 25 else main
    return (
        group * max(0, round(100 * rate) - pence)
        + a * max(0, round(100 * phase) - pence)
    ) / 100


def draw_person(rng, year, kind):
    pattern = rng.choice(
        ["52S", "52W", "52A", "13S", "13W", "part", "over", "none"],
        p=[0.22, 0.22, 0.06, 0.18, 0.18, 0.06, 0.04, 0.04],
    )
    s, w, a = {
        "52S": (52, 0, 0), "52W": (0, 52, 0), "52A": (0, 0, 52), "13S": (39, 0, 13),
        "13W": (0, 39, 13), "part": (int(rng.integers(1, 51)), 0, 0),
        "over": (30, 30, 10), "none": (0, 0, 0),
    }[pattern]
    weekly = float(
        rng.choice([0, 0, 0, 10, 21, 36.55, 60, 84.99, 85, 85.01, 105, 160, 240, 400])
    )
    # A few leave the weekly pension out, or have an annual pension only.
    entered = rng.random() > 0.1
    annual = 52 * weekly
    old = float(rng.choice([100, 200, 300])) if kind == "old" else None
    if kind == "old":
        weekly, entered, annual = 0.0, False, float(rng.choice([0, 0, 2_000]))
    return dict(
        pattern=str(pattern), s=s, w=w, a=a, weekly=weekly, entered=bool(entered),
        annual=annual, old=old, met=bool(rng.random() > 0.05), facts=True,
        age=int(rng.choice([20, 23, 26, 29, 35, 42, 50, 58])),
        report=float(rng.choice([0, 0, 0, 0, 1_000, 5_000])),
        disabled=bool(rng.random() < 0.2), pay=float(rng.choice([0, 0, 0, 5_000])),
        carer=bool(rng.random() < 0.08),
    )


def draw_home(rng, year, kind):
    nation = str(rng.choice(NATIONS, p=[0.25, 0.4, 0.2, 0.15]))
    uc = bool(rng.random() < 0.5)
    families = []
    for f in range(2 if rng.random() < 0.15 else 1):
        first = draw_person(rng, year, kind)
        people = [first]
        if rng.random() < 0.45:
            second = draw_person(rng, year, kind)
            if rng.random() < 0.6:
                second = dict(
                    facts=False, disabled=bool(rng.random() < 0.15), carer=False,
                    pay=float(rng.choice([0, 0, 6_000, 14_000])), annual=0.0, report=0.0,
                )
            second["age"] = max(18, first["age"] + int(rng.integers(-5, 6)))
            people.append(second)
        families.append(dict(
            people=people, child=bool(rng.random() < 0.2), uc=uc if f == 0 else bool(rng.random() < 0.5),
            previous=float(rng.choice([-1, 8_000])),
        ))
    return dict(
        nation=nation, families=families, tenant=bool(rng.random() < 0.7),
        council_tax=1_500.0, hb=bool(rng.random() < 0.5),
        applicant=bool(rng.random() < 0.4),
    )


def build(homes, year, mode, awards=None, decisions=None):
    people, benunits, households = {}, {}, {}
    order = []

    def dated(inputs):
        return {
            k: v if isinstance(v, dict) else {year: v}
            for k, v in inputs.items()
            if k in system.variables
        }

    for h, home in enumerate(homes):
        members = []
        for f, family in enumerate(home["families"]):
            names = []
            for i, p in enumerate(family["people"]):
                name = f"p{h}_{f}_{i}"
                names.append(name)
                order.append(name)
                inputs = {
                    "age": p["age"], "employment_income": p["pay"],
                    "hours_worked": 1_600 if p["pay"] > 5_000 else 0,
                    "private_pension_income": p["annual"],
                    "esa_contrib_reported": p["report"],
                    "is_disabled_for_benefits": p["disabled"],
                    "council_tax_benefit_reported": 100 if i == 0 and f == 0 else 0,
                    "housing_benefit_reported": 1 if i == 0 and f == 0 and home["hb"] and not family["uc"] else 0,
                    "care_hours": 40 if p["carer"] else 0,
                    "cares_for_severely_disabled_person": p["carer"],
                    "would_claim_carers_allowance": p["carer"],
                    "is_claimant_or_partner": True,
                    "is_council_tax_reduction_applicant": home["applicant"] and i == 0 and f == 0,
                }
                if mode == "bench" and awards[name] is not None:
                    inputs["esa_contrib_reported"] = awards[name]
                if mode == "bench":
                    inputs["uc_limited_capability_for_WRA"] = decisions[name][0]
                    inputs["uc_limited_capability_for_work"] = decisions[name][1]
                if p["facts"] and mode != "bench":
                    inputs.update({
                        "esa_contrib_use_assessed_award": mode == "on",
                        "esa_contrib_assessed_conditions_met": p["met"],
                        "esa_contrib_assessed_support_group_weeks": p["s"],
                        "esa_contrib_assessed_work_related_group_weeks": p["w"],
                        "esa_contrib_assessed_assessment_phase_weeks": p["a"],
                    })
                    if p["entered"]:
                        inputs["esa_contrib_assessed_weekly_pension"] = p["weekly"]
                    elif p["old"] is not None:
                        inputs["esa_contrib_assessed_weekly_pension"] = {year - 1: p["old"]}
                people[name] = dated(inputs)
            if family["child"]:
                name = f"c{h}_{f}"
                names.append(name)
                order.append(name)
                people[name] = dated({"age": 6, "is_claimant_or_partner": False})
            benunits[f"b{h}_{f}"] = {"members": names, **dated({
                "would_claim_uc": family["uc"], "would_claim_uc_at_legacy_closure": family["uc"],
                "tax_credits_previous_year_income": family["previous"],
                "would_claim_WTC": True, "would_claim_CTC": True,
            })}
            members += names
        households[f"h{h}"] = {"members": members, **dated({
            "country": home["nation"], "council_tax": home["council_tax"], "savings": 0,
            "rent": 9_000 if home["tenant"] else 0,
            "tenure_type": "RENT_FROM_COUNCIL" if home["tenant"] else "OWNED_OUTRIGHT",
        })}
    sim = Simulation(situation={"people": people, "benunits": benunits, "households": households})
    return sim, order


def results(sim, order, year):
    out = {}
    for v in HOUSEHOLD:
        if v not in system.variables:
            continue
        values = sim.calculate(v, year)
        entity = system.variables[v].entity.key
        out[v] = [entity, np.asarray(values, dtype=float).round(4).tolist()]
    for v in PEOPLE:
        out["person:" + v] = ["person", np.asarray(sim.calculate(v, year), dtype=float).round(4).tolist()]
    return out


@pytest.mark.parametrize("year", list(RATES))
def test_print(year):
    packs = []
    for k, (kind, count) in enumerate((("plain", 105), ("old", 15))):
        rng = np.random.default_rng([SEED, year, k])
        homes = [draw_home(rng, year, kind) for _ in range(count)]
        sim, order = build(homes, year, "off")
        pack = dict(year=year, kind=kind, homes=homes, order=order, off=results(sim, order, year))
        if HAS_CHANGE:
            on, _ = build(homes, year, "on")
            pack["on"] = results(on, order, year)
            used = np.asarray(on.calculate("has_assessed_esa_contrib_award", year), dtype=bool)
            pack["used"] = used.astype(int).tolist()
            facts = {
                f"p{h}_{f}_{i}": p
                for h, home in enumerate(homes)
                for f, family in enumerate(home["families"])
                for i, p in enumerate(family["people"]) if p["facts"]
            }
            wra = pack["on"]["person:uc_limited_capability_for_WRA"][1]
            work = pack["on"]["person:uc_limited_capability_for_work"][1]
            awards = {n: hand_award(facts[n], year) if u else None for n, u in zip(order, used)}
            decisions = {}
            for n, u, r, l in zip(order, used, wra, work):
                p = facts.get(n)
                decisions[n] = (
                    (p["s"] > 0, p["s"] + p["w"] > 0 or p["disabled"]) if u else (bool(r), bool(l))
                )
            bench, _ = build(homes, year, "bench", awards, decisions)
            pack["bench"] = results(bench, order, year)
        packs.append(pack)
    data = base64.b64encode(zlib.compress(json.dumps(packs).encode(), 9)).decode()
    size = 30_000
    pytest.fail(
        "\n".join(
            f"DATA {year} {i:03d} {data[j:j + size]}"
            for i, j in enumerate(range(0, len(data), size))
        )
    )
