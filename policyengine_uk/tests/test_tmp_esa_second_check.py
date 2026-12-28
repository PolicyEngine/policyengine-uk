"""Throwaway: made-up homes, results printed as a failure. Red on purpose."""

import base64
import hashlib
import json
import zlib

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation
from policyengine_uk.system import system

SEED = 812357
NEW = "esa_contrib_use_assessed_award" in system.variables
# Weekly, in pence: main, under 25, support (new claim), support (saved), work-related.
LAW = {
    2015: (7310, 5790, 3620, 3620, 2905),
    2016: (7310, 5790, 3620, 3620, 2905),
    2017: (7310, 5790, 3620, 3655, 0),
    2019: (7310, 5790, 3855, 3855, 0),
    2021: (7470, 5920, 3940, 3940, 0),
    2022: (7700, 6105, 4060, 4060, 0),
    2023: (8480, 6720, 4470, 4470, 0),
    2025: (9205, 7290, 4850, 4850, 0),
    2026: (9555, 7565, 5035, 5035, 0),
}
LATER = (2027, 2028, 2029, 2030, 2031, 2032)
SPLITS = [
    (52, 0, 0), (0, 52, 0), (0, 0, 52), (39, 0, 13), (0, 39, 13), (60, 0, 0),
    (0, 55, 13), (0, 0, 60),
]
BAD = [(51, 0, 0), (38, 0, 13), (0, 40, 12), (30, 30, 10), (0, 0, 13), (0, 0, 0), (26, 26, 0)]
SHOW = """esa_contrib esa income_tax universal_credit uc_LCWRA_element uc_LCW_element
uc_carer_element uc_work_allowance uc_benefit_cap_reduction is_uc_eligible
claims_universal_credit housing_benefit housing_benefit_applicable_amount
housing_benefit_applicable_income council_tax_reduction
council_tax_reduction_working_age_applicable_amount
council_tax_reduction_working_age_applicable_income
council_tax_reduction_working_age_personal_allowance
council_tax_reduction_working_age_adult_premiums
council_tax_reduction_working_age_has_universal_credit
council_tax_reduction_devolved_working_age working_tax_credit child_tax_credit
child_benefit income_support pension_credit carers_allowance winter_heating_payment
scottish_child_payment tax_free_childcare household_benefits household_tax
household_net_income""".split()
PEOPLE = """esa_contrib uc_limited_capability_for_WRA uc_limited_capability_for_work
is_disabled_for_benefits""".split()


def rates(year):
    if year in LAW:
        return LAW[year]
    p = system.parameters(str(year)).gov.dwp.ESA.contrib
    main, young, support = (
        round(100 * float(x))
        for x in (p.main_rate, p.assessment_phase_rate_under_25, p.support_component)
    )
    return main, young, support, support, 0


def split(p):
    """Weeks (support, work, assessment) of a complete year, or None."""
    if not p.get("facts") or not p["met"]:
        return None
    s, w, a = p["weeks"]
    if s and w:
        return None
    g = s + w
    if a == 0 and g >= 52:
        a, g = 0, 52
    elif a == 13 and g >= 39:
        g = 39
    elif g == 0 and a >= 52:
        a = 52
    else:
        return None
    return (g if s else 0, g if w else 0, a)


def by_law(p, year):
    weeks = split(p)
    if weeks is None:
        return None
    s, w, a = weeks
    main, young, new, saved, work = rates(year)
    pension = round(100 * p["weekly"])
    # Half of the excess; a fraction of a penny counts for the claimant.
    off = max(0, pension - 8500) // 2
    group = main + (work if w else new if a else saved)
    start = young if p["age"] < 25 else main
    return ((s + w) * max(0, group - off) + a * max(0, start - off)) / 100


def edges(year, weeks):
    main, young, new, saved, work = rates(year)
    s, w, a = weeks
    group = main + (work if w else new if a else saved)
    ends = {round((8500 + 2 * x) / 100, 2) for x in ((group,) if s + w else ()) + ((main,) if a else ())}
    out = [84.99, 85, 85.01, 85.02]
    for e in sorted(ends):
        out += [e - 0.02, e - 0.01, e, e + 0.01]
    return [round(x, 2) for x in out]


def person(rng, year, **more):
    weeks = SPLITS[rng.integers(len(SPLITS))]
    weekly = float(rng.choice([0, 0, 0, 12.5, 30, 45, 60, 85, 100, 150, 220, 420]))
    p = dict(
        facts=True, met=True, weeks=weeks, weekly=weekly, entered=True, old=None,
        annual=52 * weekly, age=int(rng.choice([19, 22, 24, 25, 30, 41, 50, 60])),
        report=0.0, disabled=bool(rng.random() < 0.25), pip=bool(rng.random() < 0.08),
        pay=float(rng.choice([0, 0, 0, 3_000, 7_000])), more={},
    )
    p.update(more)
    return p


def plain_partner(rng):
    return dict(
        facts=False, annual=float(rng.choice([0, 0, 2_600])), report=0.0, pay=float(rng.choice([0, 0, 4_000, 15_000])),
        age=int(rng.choice([22, 35, 48, 60])), disabled=bool(rng.random() < 0.25), pip=False, more={},
    )


def family(rng, year, uc=None, **more):
    people = [person(rng, year, **more)]
    r = rng.random()
    if r < 0.25:
        people.append(person(rng, year, **more))
    elif r < 0.5:
        people.append(plain_partner(rng))
        if rng.random() < 0.5:
            people.reverse()
    return dict(
        people=people, uc=bool(rng.random() < 0.5) if uc is None else uc,
        children=int(rng.choice([0, 0, 0, 1, 2])),
    )


def home(rng, families, nation=None, **more):
    h = dict(
        nation=nation or str(rng.choice(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"], p=[0.2, 0.4, 0.28, 0.12])),
        families=families, rent=float(rng.choice([0, 6_000, 12_000])), tax=float(rng.choice([900, 1_500, 2_400])),
        applicant=int(rng.choice([-1, -1, 0, 1])), hb=bool(rng.random() < 0.4), more={}, scotland_uc=None,
    )
    h.update(more)
    return h


def draw(kind, year, n=None):
    rng = np.random.default_rng([SEED, year, sorted(KINDS).index(kind)])
    homes = []
    if kind == "plain":
        for _ in range(n or 64):
            homes.append(home(rng, [family(rng, year) for _ in range(2 if rng.random() < 0.15 else 1)]))
    elif kind == "edge":
        for i, weeks in enumerate(SPLITS[:5]):
            for j, weekly in enumerate(edges(year, weeks)):
                p = person(rng, year, weeks=weeks, weekly=weekly, annual=52 * weekly, disabled=False, pip=False, pay=0.0, age=22 if j % 5 == 4 else 50)
                homes.append(home(rng, [dict(people=[p], uc=(i + j) % 2 == 0, children=0)], nation=["ENGLAND", "SCOTLAND", "WALES"][j % 3]))
    elif kind == "old":
        for _ in range(14):
            f = family(rng, year, weekly=0.0, entered=False, old=float(rng.choice([90, 200, 400])), annual=float(rng.choice([0, 0, 4_420])))
            homes.append(home(rng, [f]))
    elif kind == "report":
        for _ in range(28):
            f = family(rng, year)
            for p in f["people"]:
                if rng.random() < 0.7:
                    p["report"] = float(rng.choice([500, 4_000, 7_000]))
            homes.append(home(rng, [f]))
    elif kind == "bad":
        for _ in range(16):
            f = family(rng, year, uc=None)
            f["people"] = [person(rng, year, weeks=BAD[rng.integers(len(BAD))], report=float(rng.choice([0, 3_000])))]
            if rng.random() < 0.4:
                f["people"][0].update(weeks=(52, 0, 0), met=False)
            homes.append(home(rng, [f]))
    elif kind == "decision":
        for _ in range(20):
            f = family(rng, year, uc=True)
            for p in f["people"]:
                p["more"] = {"uc_limited_capability_for_WRA": bool(rng.random() < 0.5)}
                p["more"]["uc_limited_capability_for_work"] = p["more"]["uc_limited_capability_for_WRA"] or bool(rng.random() < 0.5)
            homes.append(home(rng, [f]))
    elif kind == "cap":
        for _ in range(16):
            f = family(rng, year, uc=bool(rng.random() < 0.8), disabled=False, pip=False)
            f["children"] = 3
            homes.append(home(rng, [f], rent=26_000.0, more={"tenure_type": "RENT_PRIVATELY"}))
    elif kind == "legacy":
        for _ in range(16):
            f = family(rng, year)
            f["people"][0]["more"] = {"esa_income_reported": float(rng.choice([0, 2_000])), "income_support_reported": float(rng.choice([0, 0, 1_000]))}
            homes.append(home(rng, [f], rent=9_000.0, hb=True))
    elif kind == "london":
        for area in ("MERTON", "NEWHAM", "KINGSTON_UPON_THAMES", "WESTMINSTER", "OXFORD"):
            for _ in range(4):
                homes.append(home(rng, [family(rng, year)], nation="ENGLAND", more={"local_authority": area, "region": "LONDON" if area != "OXFORD" else "SOUTH_EAST"}))
    elif kind == "stop":
        for name, value in (
            ("would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay", True),
            ("would_receive_aa_or_dla_care_but_for_hospital_stay", True),
            ("widowed_parents_allowance_reported", 3_000.0), ("maternity_allowance_reported", 3_000.0),
        ):
            for _ in range(3):
                f = family(rng, year)
                f["people"][0]["more"] = {name: value}
                homes.append(home(rng, [f]))
    elif kind == "ucpair":
        # Scottish and Welsh couples with a disability premium and other income.
        for _ in range(28):
            a, b = person(rng, year, disabled=bool(rng.random() < 0.5), pip=False), person(rng, year, pip=False, disabled=False)
            for p in (a, b):
                p.update(weeks=SPLITS[rng.integers(5)], age=int(rng.choice([30, 50])))
                p.update(weekly=float(rng.choice([0, 40, 80])), pay=0.0)
                p["annual"] = 52 * p["weekly"]
            if rng.random() < 0.4:
                b = dict(plain_partner(rng), pay=float(rng.choice([5_000, 9_000])))
            homes.append(home(rng, [dict(people=[a, b], uc=bool(rng.random() < 0.6), children=0)], nation=str(rng.choice(["SCOTLAND", "SCOTLAND", "WALES"]))))
    return homes


KINDS = ("plain", "edge", "old", "report", "bad", "decision", "cap", "legacy", "london", "stop", "ucpair")


def build(homes, year, mode, truth=None, scenario=None):
    people, benunits, households, order = {}, {}, {}, []

    def dated(inputs):
        return {k: v if isinstance(v, dict) else {year: v} for k, v in inputs.items() if k in system.variables}

    for h, hm in enumerate(homes):
        members = []
        for f, fam in enumerate(hm["families"]):
            names = []
            for i, p in enumerate(fam["people"]):
                name = f"p{h}_{f}_{i}"
                x = {
                    "age": p["age"], "employment_income": p["pay"], "hours_worked": 1_700 if p["pay"] > 9_000 else 0,
                    "private_pension_income": p["annual"], "esa_contrib_reported": p["report"],
                    "is_claimant_or_partner": True,
                    "council_tax_benefit_reported": 100 if f == 0 and i == 0 else 0,
                    "housing_benefit_reported": 100 if hm["hb"] and f == 0 and i == 0 and not fam["uc"] else 0,
                    "is_council_tax_reduction_applicant": f == 0 and hm["applicant"] == i,
                    "is_disabled_for_benefits": p["disabled"] or p["pip"],
                    "pip_dl_category": "ENHANCED" if p["pip"] else "NONE",
                    **p["more"],
                }
                if p.get("facts") and mode != "bench":
                    x.update({
                        "esa_contrib_use_assessed_award": mode == "on",
                        "esa_contrib_assessed_conditions_met": p["met"],
                        "esa_contrib_assessed_support_group_weeks": p["weeks"][0],
                        "esa_contrib_assessed_work_related_group_weeks": p["weeks"][1],
                        "esa_contrib_assessed_assessment_phase_weeks": p["weeks"][2],
                    })
                    if p["entered"]:
                        x["esa_contrib_assessed_weekly_pension"] = p["weekly"]
                    elif p["old"] is not None:
                        x["esa_contrib_assessed_weekly_pension"] = {year - 1: p["old"]}
                if mode == "bench":
                    x.update(truth[name])
                people[name] = dated(x)
                names.append(name)
                order.append(name)
            for c in range(fam["children"]):
                name = f"c{h}_{f}_{c}"
                people[name] = dated({"age": 4 + 3 * c, "is_claimant_or_partner": False, **(truth[name] if mode == "bench" else {})})
                names.append(name)
                order.append(name)
            benunits[f"b{h}_{f}"] = {"members": names, **dated({"would_claim_uc": fam["uc"], "would_claim_uc_at_legacy_closure": fam["uc"]})}
            members += names
        households[f"h{h}"] = {"members": members, **dated({
            "country": hm["nation"], "council_tax": hm["tax"], "savings": 0, "rent": hm["rent"],
            "tenure_type": "RENT_FROM_COUNCIL" if hm["rent"] else "OWNED_OUTRIGHT", **hm["more"],
        })}
    extra = {"scenario": scenario} if scenario is not None else {}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households}, **extra), order


def show(sim, year):
    out = {}
    for v in SHOW:
        if v in system.variables:
            out[v] = [system.variables[v].entity.key, np.asarray(sim.calculate(v, year), dtype=float).round(3).tolist()]
    for v in PEOPLE:
        out["p:" + v] = ["person", np.asarray(sim.calculate(v, year), dtype=float).round(3).tolist()]
    return out


def bits(sim, year, names):
    out = {}
    for v in names:
        if v in system.variables:
            a = np.asarray(sim.calculate(v, year))
            out[v] = hashlib.sha256(str(a.dtype).encode() + a.tobytes()).hexdigest()[:12]
    return out


def pack_for(kind, year, scenario=None, n=None):
    homes = draw(kind, year, n)
    off, order = build(homes, year, "off", scenario=scenario)
    pack = dict(kind=kind, year=year, homes=homes, order=order, off=show(off, year), bits=bits(off, year, SHOW + PEOPLE))
    facts = {f"p{h}_{f}_{i}": (p, fam) for h, hm in enumerate(homes) for f, fam in enumerate(hm["families"]) for i, p in enumerate(fam["people"])}
    claims = off.map_result(off.calculate("claims_universal_credit", year), "benunit", "person") > 0
    claims = dict(zip(order, claims.tolist()))
    truth = {}
    if NEW:
        p = system.parameters(str(year)).gov.local_authorities
        pack["ctr"] = {
            n: [float(x) for x in (w.esa_component.work_related_activity, w.esa_component.support, w.adult_premiums.disability_premium.single, w.adult_premiums.disability_premium.couple, w.adult_premiums.enhanced_disability_premium.single, w.adult_premiums.enhanced_disability_premium.couple)]
            for n, w in (("SCOTLAND", p.scotland.council_tax_reduction.working_age), ("WALES", p.wales.council_tax_reduction.working_age))
        }
    for name, wra, lcw in zip(order, pack["off"]["p:uc_limited_capability_for_WRA"][1], pack["off"]["p:uc_limited_capability_for_work"][1]):
        t = {"uc_limited_capability_for_WRA": bool(wra), "uc_limited_capability_for_work": bool(lcw), "esa_includes_support_component": True}
        if name in facts:
            p, fam = facts[name]
            starts = claims[name] and any((split(q) or (0, 0, 0))[2] for q in fam["people"])
            weeks = split(p)
            if weeks is not None and not starts:
                t = {"esa_contrib_reported": by_law(p, year), "esa_includes_support_component": weeks[0] > 0, "uc_limited_capability_for_WRA": weeks[0] > 0, "uc_limited_capability_for_work": weeks[0] + weeks[1] > 0 or p["disabled"] or p["pip"]}
            for k in ("uc_limited_capability_for_WRA", "uc_limited_capability_for_work"):
                if k in p["more"]:
                    t[k] = p["more"][k]
        truth[name] = t
    pack["claims"] = [claims[n] for n in order]
    bench, _ = build(homes, year, "bench", truth, scenario=scenario)
    pack["bench"] = show(bench, year)
    if NEW:
        on, _ = build(homes, year, "on", scenario=scenario)
        pack["on"] = show(on, year)
        pack["used"] = np.asarray(on.calculate("has_assessed_esa_contrib_award", year)).astype(int).tolist()
    return pack


def report(label, data):
    text = base64.b64encode(zlib.compress(json.dumps(data).encode(), 9)).decode()
    size = 30_000
    pytest.fail("\n".join(f"DATA {label} {i:03d} {text[j:j + size]}" for i, j in enumerate(range(0, len(text), size))))


@pytest.mark.parametrize("year", list(LAW))
def test_homes(year):
    report(f"H{year}", [pack_for(kind, year) for kind in KINDS])


@pytest.mark.parametrize("year", LATER)
def test_later(year):
    if not NEW:
        pytest.skip("rates come from the change's parameters")
    report(f"L{year}", [pack_for(kind, year, n=14) for kind in ("plain", "old", "decision", "ucpair")])


@pytest.mark.parametrize("year", [2025, 2026, 2029])
def test_zero_health_amount(year):
    if not NEW:
        pytest.skip("rates come from the change's parameters")
    change = {"gov.dwp.universal_credit.elements.disabled.amount": 0}
    scenario = Scenario(parameter_changes=change, applied_before_data_load=True)
    report(f"Z{year}", [pack_for(kind, year, scenario, n=20) for kind in ("plain", "ucpair")])


@pytest.mark.parametrize("year", [2016, 2023, 2025, 2026])
def test_every_variable(year):
    """Bit for bit: every yearly variable with a formula, switch off, and on with a condition missing."""
    homes = draw("plain", year) + draw("report", year) + draw("legacy", year)
    out = {}
    for mode in ("off", "on"):
        for hm in homes:
            for fam in hm["families"]:
                for p in fam["people"]:
                    if mode == "on" and "met" in p:
                        p["met"] = False
        sim, _ = build(homes, year, mode)
        result, bad = {}, []
        for v in sorted(system.variables):
            variable = system.variables[v]
            if str(variable.definition_period) != "year" or v.startswith("esa_contrib_"):
                continue
            try:
                a = np.asarray(sim.calculate(v, year))
                result[v] = hashlib.sha256(str(a.dtype).encode() + a.tobytes()).hexdigest()[:10]
            except Exception as error:
                bad.append([v, type(error).__name__])
        out[mode] = result
        out[mode + "_errors"] = bad
    report(f"B{year}", [out])


FACTS = {"esa_contrib_use_assessed_award": True, "esa_contrib_assessed_conditions_met": True}


def adult(s=0, w=0, a=0, weekly=None, age=50, **more):
    x = {"age": age, **FACTS, "esa_contrib_assessed_support_group_weeks": s, "esa_contrib_assessed_work_related_group_weeks": w, "esa_contrib_assessed_assessment_phase_weeks": a, **more}
    if weekly is not None:
        x["esa_contrib_assessed_weekly_pension"] = weekly
        x.setdefault("private_pension_income", 52 * weekly)
    return x


ENG = {"country": "ENGLAND"}
LET = {"rent": 12_000, "tenure_type": "RENT_FROM_COUNCIL"}
SIX = {"rent": 6_000, "tenure_type": "RENT_FROM_COUNCIL"}
BILL = {"council_tax": 1_500, "savings": 0}
CTR = {"council_tax_benefit_reported": 100}
HB = {"housing_benefit_reported": 100}
DIS = {"is_disabled_for_benefits": True}
UC, NO = {"would_claim_uc": True}, {"would_claim_uc": False}
APP = {"is_council_tax_reduction_applicant": True}


def london(area):
    return {**ENG, **BILL, "region": "LONDON", "local_authority": area}


CASES = {
    "p105": (2025, [adult(52, weekly=105)], UC, ENG),
    "scot23": (2023, [adult(w=52, weekly=30, age=29, **CTR)], UC, {"country": "SCOTLAND", **LET, **BILL}),
    "scot25": (2025, [adult(w=52, weekly=60, age=29, **CTR)], UC, {"country": "SCOTLAND", **LET, **BILL}),
    "scot25no": (2025, [adult(w=52, weekly=60, age=29, **CTR)], NO, {"country": "SCOTLAND", **LET, **BILL}),
    "wales25": (2025, [adult(52, **CTR)], NO, {"country": "WALES", **LET, **BILL}),
    "oldpension": (2025, [adult(52, private_pension_income=0, esa_contrib_assessed_weekly_pension={2024: 200})], UC, {**ENG, **LET}),
    "new2017": (2017, [adult(39, a=13)], NO, ENG),
    "scot2015": (2015, [adult(w=52, age=35)], UC, {"country": "SCOTLAND", **LET}),
    "hb": (2025, [adult(52, **HB)], NO, {**ENG, **LET}),
    "wait": (2025, [adult(39, a=13, weekly=160)], UC, {**ENG, **LET}),
    "kingston": (2025, [adult(w=52, weekly=60, **CTR)], NO, london("KINGSTON_UPON_THAMES")),
    "merton": (2025, [adult(39, a=13, weekly=105, **CTR)], NO, london("MERTON")),
    "westminster": (2025, [adult(52, **CTR)], NO, london("WESTMINSTER")),
    "uc105both": (2025, [adult(52, weekly=105)], UC, {**ENG, **LET}),
    "uc105no annual": (2025, [adult(52, weekly=105, private_pension_income=0)], UC, {**ENG, **LET}),
    "uc26": (2026, [adult(52)], UC, {**ENG, **LET}),
    "uc26new": (2026, [adult(52)], {**UC, "uc_receives_new_claimant_health_element": True}, {**ENG, **LET}),
    "wtc no last year": (2019, [adult(w=52, employment_income=14_200, hours_worked=1_600, working_tax_credit_reported=1), {"age": 50}, {"age": 7}], {**NO, "would_claim_WTC": True}, ENG),
    "wtc last year": (2019, [adult(w=52, employment_income=14_200, hours_worked=1_600, working_tax_credit_reported=1), {"age": 50}, {"age": 7}], {**NO, "would_claim_WTC": True, "tax_credits_previous_year_income": 14_200}, ENG),
    "direct": (2025, [adult(52, employment_income=8_000, esa_contrib=2_000)], {}, ENG),
    "carer": (2019, [adult(52, age=42, care_hours=40, cares_for_severely_disabled_person=True, would_claim_carers_allowance=True), {"age": 45, "employment_income": 14_200, "hours_worked": 1_600, "working_tax_credit_reported": 1}, {"age": 7}], {**NO, "would_claim_WTC": True, "tax_credits_previous_year_income": 14_200}, ENG),
    # Housing Benefit with the disability premium.
    "hbdp w52 p150": (2025, [adult(w=52, weekly=150, **HB, **DIS)], NO, {**ENG, **SIX}),
    "hbdp a52 p150": (2025, [adult(a=52, weekly=150, **HB, **DIS)], NO, {**ENG, **SIX}),
    "hbdp a13w39 p150": (2025, [adult(w=39, a=13, weekly=150, **HB, **DIS)], NO, {**ENG, **SIX}),
    "hbdp a13s39 p150": (2025, [adult(39, a=13, weekly=150, **HB, **DIS)], NO, {**ENG, **SIX}),
    "hbdp w52 p110 2015": (2015, [adult(w=52, weekly=110, **HB, **DIS)], NO, {**ENG, **SIX}),
    "hb w52 p150 no dp": (2025, [adult(w=52, weekly=150, **HB)], NO, {**ENG, **SIX}),
    "hb a52 p0": (2025, [adult(a=52, **HB)], NO, {**ENG, **SIX}),
    "hbdp w52 p0": (2025, [adult(w=52, **HB, **DIS)], NO, {**ENG, **SIX}),
    # Scottish couples on Universal Credit; the rule for either partner came in on 3 November 2022.
    **{
        f"scotuc {y} {k} {o}": (y, [adult(**{**dict(s=0, w=0), **one}, **DIS, **APP, **CTR), {**two, "age": 50, "private_pension_income": o}], UC, {"country": "SCOTLAND", **LET, **BILL})
        for y in (2022, 2023)
        for o in (6_000, 12_000)
        for k, one, two in (("partner support", dict(met=0), adult(52)), ("partner work", dict(met=0), adult(w=52)), ("own work partner support", dict(w=52), adult(52)))
        if one != dict(met=0)
    },
    **{
        f"scotuc {y} partner only {g} {o}": (y, [{"age": 50, **DIS, **APP, **CTR}, {**adult(**{g: 52}), "private_pension_income": o}], UC, {"country": "SCOTLAND", **LET, **BILL})
        for y in (2022, 2023) for o in (6_000, 9_000, 12_000) for g in ("s", "w")
    },
}
SEEN = "esa_contrib universal_credit uc_LCWRA_element uc_LCW_element housing_benefit housing_benefit_applicable_amount housing_benefit_applicable_income council_tax_reduction council_tax_reduction_working_age_applicable_amount council_tax_reduction_working_age_applicable_income council_tax_reduction_working_age_has_universal_credit working_tax_credit carers_allowance income_tax social_security_income household_net_income".split()


def test_cases():
    out = {}
    for name, (year, people, fam, home_) in CASES.items():
        def dated(x):
            return {k: v if isinstance(v, dict) else {year: v} for k, v in x.items() if k in system.variables}
        ids = [f"p{i}" for i in range(len(people))]
        sim = Simulation(situation={
            "people": {i: dated(p) for i, p in zip(ids, people)},
            "benunits": {"b": {"members": ids, **dated(fam)}},
            "households": {"h": {"members": ids, **dated(home_)}},
        })
        out[name] = {v: round(float(np.sum(np.asarray(sim.calculate(v, year), dtype=float))), 2) for v in SEEN}
    report("C2025", [out])
