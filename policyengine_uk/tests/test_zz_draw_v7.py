"""Throwaway comparison of made-up homes, not for merging."""

import base64
import hashlib
import json
import zlib
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import add
from policyengine_uk.system import system

COUNT = "housing_benefit_unused_bedrooms"
OTHER = "has_other_housing_benefit_shared_rate_exemption"
NEW = COUNT in system.variables
HB = "housing_benefit"
AREAS = [
    ("SOUTH_EAST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "LOTHIAN"),
    ("NORTHERN_IRELAND", "BELFAST"), ("NORTH_EAST", "SUNDERLAND"), ("WALES", "SWANSEA"),
    ("YORKSHIRE", "HULL_EAST_RIDING"), ("NORTHERN_IRELAND", "NORTH_WEST_NI"), ("SCOTLAND", "GREATER_GLASGOW"),
]
# HB Regs 2006 Sch 3: child allowance (2(1)), work-related activity (23) and support (24) components.
CHILD = {**{y: 66.90 for y in range(2015, 2020)}, 2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66}
WORK = {**{y: 29.05 for y in range(2015, 2020)}, 2020: 29.55, 2021: 29.70, 2022: 30.60, 2023: 33.70, 2024: 35.95, 2025: 36.55}
SUPPORT = {2015: 36.20, 2016: 36.20, 2017: 36.55, 2018: 37.65, 2019: 38.55, 2020: 39.20, 2021: 39.40, 2022: 40.60, 2023: 44.70, 2024: 47.70, 2025: 48.50}
CARER_LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196}
ASSESSMENT = {**{y: 57.90 for y in range(2015, 2020)}, 2020: 58.90, 2021: 59.20, 2022: 61.05, 2023: 67.20, 2024: 71.70, 2025: 72.90}
DISABLED = ("blind", "afip", "pip_m", "pip_dl", "dla_m", "dla_low", "sda", "ib")
NEEDS = ["", "", "", "", "", "", "flag", "support", "wrag", "credits", "mainphase", "carer", "carer"] + list(DISABLED)
RESULTS = [
    HB, "housing_benefit_LHA_rate", "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms",
    "is_housing_benefit_young_individual", "is_housing_benefit_qualifying_parent_or_carer", "housing_benefit_benefit_cap_reduction",
    "housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit_non_dep_deductions",
    "universal_credit", "pension_credit", "council_tax_benefit", "best_start_grant", "best_start_foods", "income_tax",
    "national_insurance", "child_benefit", "income_support", "carers_allowance", "warm_home_discount", "winter_fuel_allowance",
    "scottish_benefit_cap_mitigation", "northern_ireland_benefit_cap_payment", "household_net_income",
]


def pick(rng, social=False, carer=True):
    region, brma = rng.choice(AREAS)
    age = rng.choice([18, 20, 23, 24, 26, 30, 33, 34, 35, 39, 45, 52, 58, 63, 70, 78])
    kind = rng.choice(["placed"] * 4 + ["adopt"] + ["gap"] * 4 + ["leaver", "both", "none"]) if carer else rng.choice(["none"] * 3 + ["gap", "placed"])
    need = rng.choice(NEEDS) if age < 64 else rng.choice(["", "", "pip_m", "carer"])
    couple = rng.random() < 0.3
    own = [(rng.choice([1, 4, 8, 9, 10, 12, 15, 16]), rng.random() < 0.5) for _ in range(rng.choice([1, 2, 3]))] if 25 < age < 60 and rng.random() < 0.2 else []
    placed = {"placed": [(rng.choice([1, 5, 11, 14, 16, 17]), rng.random() < 0.5) for _ in range(rng.choice([1, 1, 2]))], "adopt": [(rng.choice([1, 6]), False)],
              "leaver": [(rng.choice([16, 17]), True)], "both": [(17, True), (rng.choice([3, 9, 12]), False)]}.get(kind, [])
    single_young = age < 35 and not couple and not own
    permit = need in ("support", "wrag", "credits", "mainphase", "sda", "ib") and rng.random() < 0.5
    earner = need not in ("support", "wrag", "credits", "mainphase", "sda", "ib")
    return dict(
        region=region, brma=brma, kind=kind, age=age, need=need, couple=couple, own=own, placed=placed,
        permit=permit, permit_entered=permit and rng.random() < 0.5, temp=need in ("", "flag") and rng.random() < 0.12,
        holder=int(couple and need != "" and not permit and rng.random() < 0.4),
        care=rng.choice([""] * 5 + ["claimant", "placed"]) if kind not in ("leaver", "both") else "",
        guest=rng.choice([""] * 6 + ["adult", "worker", "two", "esa22", "leave", "student"]), grown=20 if age > 45 and rng.random() < 0.15 else 0,
        tenure=rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA"]) if social else "RENT_PRIVATELY",
        pay=(4940 if permit else "carer" if need == "carer" else rng.choice([0, 5000, 8000, 11000, 14500, 19000])) if permit or (earner and age < 75) else 0,
        partner_pay=rng.choice([0, 0, 7000, 15000]) if couple and not permit else 0, trade=rng.choice([0] * 8 + [-2000, 4000]) if earner and need != "carer" else 0,
        hours=rng.choice([0, 16, 30]), pension=rng.choice([0, 1500, 4000, 7000]) if (need in ("credits", "mainphase", "sda", "ib", "support", "wrag") or age > 60) else 0,
        weekly=rng.choice([0, 10, 45]), savings=rng.choice([0] * 5 + [7000, 12000, 15500]), rent=rng.choice([5200, 7800, 9500, 12500, 21000, 32000]),
        beds=rng.choice([1, 2, 3, 4]), shares=rng.random() < 0.08, uc=age < 64 and rng.random() < 0.05, entry=rng.choice([0] * 7 + [1, 2, -1]) if kind != "none" else -1,
        other=single_young and rng.random() < (0.9 if kind == "none" else 0.2), student=age < 27 and rng.random() < 0.15, false=rng.random() < 0.5,
    )


def table(values, year):
    if year in values:
        return values[year]
    older = lambda y: float(system.parameters(f"{y}-04-30").gov.dwp.housing_benefit.allowances.single.older)
    return values[2025] * older(year) / older(2025)


def build(homes, year, entries):
    y = lambda v: {year: v}
    people, units, places, index = {}, {}, {}, []
    hb = system.parameters(f"{year}-04-30").gov.dwp.housing_benefit.allowances.single.older
    for i, h in enumerate(homes):
        members = {"family": [], "guest": []}

        def person(name, unit="family", **facts):
            base = dict(
                is_household_head=False, is_claimant_or_partner=False, is_male=False, employment_income=0, self_employment_income=0, private_pension_income=0,
                is_looked_after_by_local_authority=False, is_placed_for_adoption=False, is_excluded_from_benefits_under_leaving_care_act=False,
                is_housing_benefit_approved_foster_parent_without_placement=False, is_approved_foster_parent_without_placement=False,
                dla_sc_middle_plus=False, has_non_resident_overnight_carer=False, housing_benefit_reported=0, esa_contrib_reported=0, pip_m_category="NONE",
                pip_dl_category="NONE", dla_m_category="NONE", dla_sc_category="NONE", is_disabled_for_benefits=False, current_education="NOT_IN_EDUCATION",
                is_blind=False, armed_forces_independence_payment=0, sda_reported=0, incapacity_benefit_reported=0, care_hours=0, weekly_hours=0,
                esa_income_reported=0, statutory_maternity_pay=0,
            )
            assert set(facts) - {"age", "esa_includes_support_component"} <= set(base), facts
            people[f"{name}{i}"] = {k: y(v) for k, v in {**base, **facts}.items()}
            members[unit].append(f"{name}{i}")

        need, gap = h["need"], h["kind"] == "gap"
        award = dict(
            pip_m_category="STANDARD" if need == "pip_m" else "NONE", pip_dl_category="STANDARD" if need == "pip_dl" else "NONE",
            dla_m_category="HIGHER" if need == "dla_m" else "NONE", dla_sc_category="LOWER" if need == "dla_low" else "NONE",
            is_disabled_for_benefits=need == "flag", is_blind=need == "blind", armed_forces_independence_payment=9000 if need == "afip" else 0,
            sda_reported=4500 if need == "sda" else 0, incapacity_benefit_reported=5400 if need == "ib" else 0, care_hours=40 if need == "carer" else 0,
            esa_contrib_reported=round(52 * (float(hb) + h["weekly"] + 5), 2) if need in ("support", "wrag", "mainphase") else 0,
        )
        limit = table(CARER_LIMIT, year)
        pay = round(0.97 * 52 * limit) if h["pay"] == "carer" else h["pay"]
        extra = dict(esa_includes_support_component=False)
        chunk = h["chunk"]
        for j in range(1 + h["couple"]):
            mine = award if j == h["holder"] else {}
            earns = pay if j == 0 else (0 if need == "carer" and h["holder"] == 1 else h["partner_pay"])
            facts = dict(age=h["age"], is_claimant_or_partner=True, is_household_head=j == 0, is_male=j == 1, employment_income=earns,
                         weekly_hours=(10 if h["permit"] else h["hours"]) if earns > 0 else 0, **mine)
            if chunk:
                facts["esa_includes_support_component"] = need == "support" and j == h["holder"]
            if j == 0:
                facts.update(
                    self_employment_income=h["trade"], private_pension_income=h["pension"], housing_benefit_reported=0 if h["uc"] else 1,
                    is_housing_benefit_approved_foster_parent_without_placement=gap, is_approved_foster_parent_without_placement=gap,
                    dla_sc_middle_plus=h["care"] == "claimant", has_non_resident_overnight_carer=h["care"] == "claimant",
                    current_education="TERTIARY" if h["student"] else "NOT_IN_EDUCATION")
            person(["claimant", "partner"][j], **facts)
        none = extra if chunk else {}
        for group in ("own", "placed"):
            for j, (age, male) in enumerate(h[group]):
                cared = group == "placed" and h["care"] == "placed" and j == 0
                in_care = group == "placed" and h["kind"] != "adopt"
                person(f"{group}{j}_", age=age, is_male=male, is_looked_after_by_local_authority=in_care, is_placed_for_adoption=group == "placed" and not in_care,
                       is_excluded_from_benefits_under_leaving_care_act=in_care and h["kind"] in ("leaver", "both") and age > 15,
                       dla_sc_middle_plus=cared, has_non_resident_overnight_carer=cared, current_education="UPPER_SECONDARY" if age > 15 else "PRIMARY", **none)
        if h["grown"]:
            person("grown", age=h["grown"], employment_income=9000, weekly_hours=20, **none)
        if h["guest"]:
            who = h["guest"]
            person("guest", "guest", age={"esa22": 22, "leave": 28, "student": 21}.get(who, 44), is_claimant_or_partner=True, employment_income=16000 if who == "worker" else 0,
                   weekly_hours=35 if who in ("worker", "leave") else 0, esa_income_reported=round(52 * table(ASSESSMENT, year), 2) if who == "esa22" else 0,
                   statutory_maternity_pay=9000 if who == "leave" else 0, current_education="TERTIARY" if who == "student" else "NOT_IN_EDUCATION", **none)
            if h["guest"] == "two":
                person("mate", "guest", age=41, is_claimant_or_partner=True, is_male=True, employment_income=6000, weekly_hours=17, **none)
        facts = dict(claims_universal_credit=h["uc"], would_claim_uc=h["uc"], housing_benefit_shares_accommodation=h["shares"], housing_benefit_has_main_phase_esa=need == "mainphase",
                     housing_benefit_permitted_work_disregard=4940 if h["permit_entered"] else 0, in_specified_or_temporary_accommodation=h["temp"])
        if chunk:
            facts["housing_benefit_claimant_has_limited_capability_for_work"] = need in ("credits", "mainphase", "support", "wrag")
        if entries and NEW:
            facts[OTHER] = h["other"]
        index.append(len(units))
        units[f"family{i}"] = {"members": members["family"], **{k: y(v) for k, v in facts.items()}}
        if h["guest"]:
            facts = {**dict.fromkeys(facts, False), "housing_benefit_permitted_work_disregard": 0}
            units[f"guests{i}"] = {"members": members["guest"], **{k: y(v) for k, v in facts.items()}}
        home = dict(region=h["region"], brma=h["brma"], tenure_type=h["tenure"], rent=h["rent"], num_bedrooms=h["beds"], council_tax=1300, savings=h["savings"])
        if entries and NEW:
            home[COUNT] = h["entry"]
        places[f"home{i}"] = {"members": members["family"] + members["guest"], **{k: y(v) for k, v in home.items()}}
    return {"people": people, "benunits": units, "households": places}, np.array(index)


class Run:
    def __init__(self, homes, year, entries, guard=None):
        situation, self.index = build(homes, year, entries)
        self.people = list(situation["people"])
        self.sim, self.year = Simulation(situation=situation), year
        if NEW:
            use(self.sim, guard, year)

    def __call__(self, name):
        return np.asarray(self.sim.calculate(name, self.year)).astype(float)[self.index]


def digest(run):
    h = hashlib.sha256()
    each = {}
    for name in RESULTS:
        data = np.asarray(run.sim.calculate(name, run.year)).tobytes()
        h.update(data)
        each[name] = hashlib.sha256(data).hexdigest()[:4]
    return h.hexdigest()[:10]


def child_rooms(children):
    children = list(children)
    if not children:
        return 0
    (age, male), rest = children[0], children[1:]
    best = 1 + child_rooms(rest)
    for j, (a, m) in enumerate(rest):
        if m == male or (a < 10 and age < 10):
            best = min(best, 1 + child_rooms(rest[:j] + rest[j + 1:]))
    return best


def ceiling_of(h, year, rates, sdp):
    """The rent limit by regulation 13D (Northern Ireland 14D)."""
    ni = h["region"] == "NORTHERN_IRELAND"
    leaver = h["kind"] in ("leaver", "both")
    spare = h["entry"] != 0
    qualifies = h["kind"] in ("placed", "adopt", "gap", "both") and spare and (year >= 2017 or not ni)
    guests = {"": 0, "two": 1}.get(h["guest"], 1)
    rooms = 1 + guests + bool(h["grown"]) + leaver + sum(age > 15 for age, _ in h["own"]) + child_rooms([c for c in h["own"] if c[0] < 16])
    rooms += (h["care"] == "claimant" or (h["care"] == "placed" and bool(h["placed"]) and spare and year >= 2017)) + qualifies
    young = h["age"] < 35 and not h["couple"] and not h["own"] and h["care"] != "claimant" and not qualifies and not h["other"]
    category = min(rooms, 4)
    if (young and not (guests or h["grown"] or leaver) and not sdp) or (rooms == 1 and h["shares"] and not sdp):
        category = 0
    return min(h["rent"], rates[h["brma"]][category] * 52) if h["tenure"] == "RENT_PRIVATELY" else h["rent"]


def law(homes, year, main, rates):
    p = system.parameters(f"{year}-04-30").gov.dwp
    d = p.housing_benefit.means_test.income_disregard
    prem = p.disability_premia
    a = p.housing_benefit.allowances
    get = {n: main(n) for n in (
        "housing_benefit_severe_disability_premium_applies", "housing_benefit_applicable_amount", "housing_benefit_applicable_income", "housing_benefit_non_dep_deductions",
        "housing_benefit_net_earnings", "housing_benefit_applied_standard_earnings_disregard", "housing_benefit_applicable_income_disregard",
        "housing_benefit_pension_age_regulations_apply", "housing_benefit_eligible", "housing_benefit_on_passporting_benefit", "enhanced_disability_premium",
        "disability_premium", "housing_benefit_benefit_cap_reduction", "housing_benefit_pre_benefit_cap", "carer_premium", "housing_benefit_LHA_allowed_bedrooms",
        "housing_benefit_LHA_additional_bedrooms")}
    out = np.zeros(len(homes))
    lowest = float(p.housing_benefit.non_dep_deduction.amount.calc(np.array([0.0]))[0])
    people = [k for k in main.people]
    each = np.asarray(main.sim.calculate("household_benefits_individual_non_dep_deduction", year)).astype(float)
    guest_deduction = {i: each[people.index(f"guest{i}")] for i, h in enumerate(homes) if h["guest"]}
    for i, h in enumerate(homes):
        g = {k: float(v[i]) for k, v in get.items()}
        if not g["housing_benefit_eligible"]:
            continue
        need, couple, lone = h["need"], h["couple"], bool(h["own"]) and not h["couple"]
        ceiling = ceiling_of(h, year, rates, bool(g["housing_benefit_severe_disability_premium_applies"]))
        # Reg 74(6)-(8), reg 6(7): nothing for someone under 25 on income-related ESA
        # without a component, the lowest amount for someone on maternity leave.
        deductions = g["housing_benefit_non_dep_deductions"]
        if deductions > 0 and h["guest"] in ("esa22", "leave"):
            deductions -= guest_deduction[i] - (52 * lowest if h["guest"] == "leave" or year > 2025 else 0)
        amount, income = g["housing_benefit_applicable_amount"], g["housing_benefit_applicable_income"]
        if not g["housing_benefit_pension_age_regulations_apply"] and not g["housing_benefit_on_passporting_benefit"]:
            weekly = 0
            weekly += table(CHILD, year) * len(h["own"])
            special = False
            if need in DISABLED and not g["disability_premium"]:
                weekly += float(prem.disability_couple if couple else prem.disability_single)
                special = True
            if need == "afip" and not g["enhanced_disability_premium"]:
                weekly += float(prem.enhanced_couple if couple else prem.enhanced_single)
            if need == "support":
                weekly += table(SUPPORT, year) + (0 if g["enhanced_disability_premium"] else float(prem.enhanced_couple if couple else prem.enhanced_single))
                special = True
            if need in ("wrag", "credits", "mainphase"):
                weekly += table(WORK, year)
                special = True
            if need in ("support", "wrag") and not couple and not lone and h["age"] < 25:
                weekly += float(a.single.older - a.single.younger)
            amount += 52 * weekly
            net = max(g["housing_benefit_net_earnings"], 0)
            if h["permit"]:
                special = False
            standard = 25 if lone else 20 if special else 10 if couple else 5
            if need == "carer" and g["carer_premium"] > 0 and not lone and (h["holder"] == 0 or not couple):
                standard = 20
            standard = min(net, 52 * standard)
            if h["permit"]:
                standard = max(min(net, 4940), standard if lone else 0)
            standard = max(standard, g["housing_benefit_applied_standard_earnings_disregard"])
            additional = g["housing_benefit_applicable_income_disregard"] - g["housing_benefit_applied_standard_earnings_disregard"]
            works = (h["pay"] or 0) != 0 and h["hours"] >= 16 and h["holder"] == 0
            if special and works and additional < 1 and net >= standard + 52 * float(d.worker):
                additional = 52 * float(d.worker)
            income = max(0, income - (standard + additional - g["housing_benefit_applicable_income_disregard"]))
        award = ceiling - deductions - 0.65 * max(0, income - amount)
        award = award if award >= 26 else 0
        if g["housing_benefit_benefit_cap_reduction"] > 0 and need != "support":
            award = min(award, g["housing_benefit_pre_benefit_cap"] - g["housing_benefit_benefit_cap_reduction"])
        out[i] = max(award, 0)
    return out


def bare(benunit, period, kind="bare"):
    """A count of zero without protection, with the earlier list, or with the taper alone."""
    person = benunit.members
    leaver = benunit.any(person("is_child_or_young_person_placed_with_family", period) & person("is_excluded_from_benefits_under_leaving_care_act", period))
    keep = (benunit.household(COUNT, period) != 0) | leaver
    if kind == "bare":
        return keep
    income = add(benunit, period, ["housing_benefit_applicable_income", "housing_benefit_specified_or_temporary_accommodation_disregard"])
    tapered = income > benunit("housing_benefit_applicable_amount", period)
    if kind == "taper":
        return keep | tapered
    benefits = ["pip", "dla", "armed_forces_independence_payment", "sda", "incapacity_benefit"]
    missing = (person("is_blind", period) | (add(person, period, benefits) > 0)) & ~person("is_disabled_for_benefits", period)
    head = person("is_claimant_or_partner", period) & (missing | person("esa_includes_support_component", period) | person("has_own_esa_award", period) | person("is_entitled_to_carer_benefit", period))
    listed = benunit.any(person("is_child_or_young_person_for_housing_benefit", period) | head) | benunit("housing_benefit_claimant_has_limited_capability_for_work", period)
    return keep | (listed & tapered)


def taper_only(benunit, period):
    return bare(benunit, period, "taper")


def listed(benunit, period):
    return bare(benunit, period, "list")


READERS = ["housing_benefit_LHA_additional_bedrooms", "is_housing_benefit_qualifying_parent_or_carer", "is_housing_benefit_young_individual"]


def use(sim, guard, year):
    for name in READERS:
        space = sim.tax_benefit_system.variables[name].get_formula(f"{year}").__globals__
        space.setdefault("_ordered", space["has_spare_bedroom"])
        space["has_spare_bedroom"] = guard or space["_ordered"]


def rates_of(year):
    rates = {}
    for region, brma in AREAS:
        y = lambda v: {year: v}
        cats = "ABCDE"
        sim = Simulation(situation={
            "people": {f"p{c}": {"age": y(40)} for c in cats}, "benunits": {f"b{c}": {"members": [f"p{c}"], "housing_benefit_LHA_category": y(c)} for c in cats},
            "households": {f"h{c}": {"members": [f"p{c}"], "region": y(region), "brma": y(brma), "tenure_type": y("RENT_PRIVATELY"), "rent": y(30000)} for c in cats}})
        rates[brma] = [round(float(v) / 52, 2) for v in sim.calculate("housing_benefit_LHA_rate", year)]
    return rates


def short(h):
    return " ".join(f"{k}:{v}" for k, v in h.items() if (v not in ("", 0, False, [], -1) or k == "entry") and k not in ("region", "chunk", "false", "beds", "weekly"))


@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    rng = Random(f"one-rule-v7-fourth-{year}")
    general = [{**pick(rng, rng.random() < 0.3, carer=False), "entry": -1, "other": False, "chunk": 0} for _ in range(40)]
    carers = [{**pick(rng, social=k >= 112), "chunk": k % 2} for k in range(146)]
    out = dict(year=year)
    for h in carers:
        h["temp"] = h["temp"] and year != 2026
        if h["need"] == "credits" and not h["chunk"]:
            h["need"] = ""
    chunks = [[h for h in carers if h["chunk"] == c] for c in (0, 1)]
    mains = [Run(c, year, False) for c in chunks]
    out["hash"] = [digest(Run(general, year, False))] + [digest(m) for m in mains]
    if NEW:
        blank = [[{**h, "entry": -1, "other": False} for h in c] for c in chunks]
        out["blank_same"] = [digest(Run(c, year, True)) for c in blank] == out["hash"][1:]
        rates = rates_of(year)
        out["gap"] = {b[:5]: [r[1], r[2]] for b, r in rates.items()} if year in (2016, 2024) else 0
        homes = chunks[0] + chunks[1]
        m = np.concatenate([r(HB) for r in mains])
        right = np.concatenate([law(c, year, r, rates) for c, r in zip(chunks, mains)])
        sdp = np.concatenate([r("housing_benefit_severe_disability_premium_applies") for r in mains])
        limit_law = np.array([ceiling_of(h, year, rates, bool(s)) for h, s in zip(homes, sdp)])
        private = np.array([h["tenure"] == "RENT_PRIVATELY" for h in homes])
        plain = np.array([h["entry"] != 0 and h["kind"] not in ("leaver", "both", "none") and h["need"] in ("", "flag") and not h["own"] and h["guest"] not in ("esa22", "leave") and not h["permit"] for h in homes])
        out["n"] = [int(private.sum()), int((~private).sum()), int((m > 0).sum()), sum(h["entry"] == 0 for h in homes), sum(h["other"] for h in homes)]
        off = plain & (abs(m - right) > 0.02)
        out["oracle"] = [int(plain.sum()), int(off.sum())] + [f"{short(homes[i])} m{m[i]:.2f} L{right[i]:.2f}" for i in np.flatnonzero(off)[:1]]
        for label, guard in (("installed", None),):
            runs = [Run(c, year, True, guard) for c in chunks]
            for r in runs:
                r(HB)
            now = np.concatenate([r(HB) for r in runs])
            uc = sum(int((abs(a("universal_credit") - b("universal_credit")) > 0.001).sum()) for a, b in zip(runs, mains))
            moved = abs(now - m) > 0.01
            further = abs(now - right) > abs(m - right) + 0.02
            kinds = {}
            for i in np.flatnonzero(further):
                kinds[homes[i]["need"] or "none"] = kinds.get(homes[i]["need"] or "none", 0) + 1
            worst = sorted(np.flatnonzero(further), key=lambda i: abs(m[i] - right[i]) - abs(now[i] - right[i]))
            seen, show = set(), []
            for i in worst:
                key = homes[i]["need"]
                if key not in seen and len(show) < 3:
                    seen.add(key)
                    show.append(f"{short(homes[i])} m{m[i]:.2f} n{now[i]:.2f} L{right[i]:.2f}")
            tell = {}
            for i in np.flatnonzero(moved):
                h = homes[i]
                for tag in (h["kind"], h["brma"][:5], "couple" if h["couple"] else "single", "own" if h["own"] else "", h["need"], "other" if h["other"] else "", "pensioner" if h["age"] > 66 else "", "guest" if h["guest"] or h["grown"] else "", "care" if h["care"] else "", "loss" if h["trade"] < 0 else ""):
                    if tag:
                        tell[tag] = tell.get(tag, 0) + 1
            for name in RESULTS:
                a, b = (np.concatenate([np.asarray(r.sim.calculate(name, year)).astype(float) for r in rs]) for rs in (mains, runs))
                far = np.abs(a - b) > 0.004
                if far.any():
                    tell["=" + name] = [int(far.sum()), round(float((b - a).min()), 2), round(float((b - a).max()), 2)]
            out["tell"] = tell
            zero = np.array([h["entry"] == 0 for h in homes])
            rent = np.array([h["rent"] for h in homes])
            limit_now = np.where(private, np.minimum(rent, np.concatenate([r("housing_benefit_LHA_rate") for r in runs])), rent)
            income, amount, nd = (np.concatenate([r(n) for r in runs]) for n in ("housing_benefit_applicable_income", "housing_benefit_applicable_amount", "housing_benefit_non_dep_deductions"))
            lower = zero & ~moved & (m > 0) & (limit_now > limit_law + 0.01)
            by = np.where(nd > 0, np.where(income > amount, "both", "nd"), np.where(income > amount, "taper", "temp"))
            short_of = m < right - 0.02
            out["kept"] = dict(n=int(lower.sum()), over=int((lower & (m > right + 0.02)).sum()), under=int((lower & short_of).sum()), at=int((lower & (abs(m - right) <= 0.02)).sum()), why={k: int((lower & (by == k)).sum()) for k in ("taper", "nd", "both", "temp")})
            out["max_over"] = round(float(((m - right) * lower).max()), 2)
            out["later_same"] = int((zero & private & (m > 0)).sum())
            for label2, other_rule in (("bare", bare), ("taper", taper_only), ("list", listed)):
                x = np.concatenate([Run(c, year, True, other_rule)(HB) for c in chunks])
                worse = abs(x - right) > abs(m - right) + 0.02
                why = {}
                for i in np.flatnonzero(worse):
                    key = homes[i]["guest"] if nd[i] > 0 and income[i] <= amount[i] else ("permit" if homes[i]["permit"] else homes[i]["need"] or ("own" if homes[i]["own"] else "none"))
                    why[key] = why.get(key, 0) + 1
                first = sorted(np.flatnonzero(worse), key=lambda i: abs(m[i] - right[i]) - abs(x[i] - right[i]))[:1]
                out["r_" + label2] = dict(moved=int((abs(x - m) > 0.01).sum()), worse=int(worse.sum()), atlaw=int(((abs(x - m) > 0.01) & (abs(x - right) < 0.02)).sum()), why=why,
                                          show=[f"{short(homes[i])} m{m[i]:.2f} n{x[i]:.2f} L{right[i]:.2f}" for i in first] if label2 == "taper" else [])
            left_out = [[{**h, "other": False} for h in c] for c in chunks]
            y = np.concatenate([Run(c, year, True)(HB) for c in left_out])
            out["other_left_out"] = [int((np.array([h["other"] for h in homes]) & (abs(y - right) > abs(m - right) + 0.02)).sum()), int(np.array([h["other"] and h["entry"] == 0 for h in homes]).sum())]
            fall, rise = int(np.argmin(now - m)), int(np.argmax(now - m))
            out["ends"] = [f"{homes[i]['brma']} {short(homes[i])} m{m[i]:.2f} n{now[i]:.2f} L{right[i]:.2f}" for i in (fall, rise)]
            out["off_same"] = int((~moved & (abs(m - right) > 0.02)).sum())
            out["zero_moved"] = [int((moved & zero).sum()) for zero in (np.array([h["entry"] == 0 for h in homes]), np.array([h["other"] and h["entry"] != 0 for h in homes]))]
            out[label] = dict(moved=int(moved.sum()), up=int((now > m + 0.01).sum()), social=int((moved & ~private).sum()), uc=uc, atlaw=int((moved & (abs(now - right) < 0.02)).sum()),
                              further=int(further.sum()), kinds=kinds, show=show, low=round(float((now - m).min()), 2), high=round(float((now - m).max()), 2))
    text = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    pytest.fail("\n" + "\n".join(f"@{year}.{k // 370:02d}@" + text[k : k + 370] for k in range(0, len(text), 370)), pytrace=False)


def test_named():
    if not NEW:
        return
    gap = dict(age=40, is_household_head=True, housing_benefit_reported=1, is_housing_benefit_approved_foster_parent_without_placement=True)
    lone = dict(is_housing_benefit_approved_foster_parent_without_placement=False)
    cases = {
        "sda_work_2018": (2018, 0, dict(sda_reported=4641, is_disabled_for_benefits=True, employment_income=5200, hours_worked=520), {}, {}),
        "plain_maid_2024": (2024, 0, dict(employment_income=14500), {}, {}),
        "young_maid_2024": (2024, 0, dict(age=31, employment_income=14500), {}, {}),
        "discount_maid_2025": (2025, 0, dict(employment_income=21500), {}, dict(would_receive_warm_home_discount=True)),
        "leaver_maid_2025": (2025, 0, dict(age=24, employment_income=16000, **lone), {}, dict(would_receive_warm_home_discount=True)),
        "leaver_other_2025": (2025, 0, dict(age=24, employment_income=16000, **lone), {OTHER: True}, dict(would_receive_warm_home_discount=True)),
        "cardiff_2024": (2024, 1, dict(age=20, employment_income=8000, **lone), {}, {}),
        "cardiff_2024_other": (2024, 1, dict(age=20, employment_income=8000, **lone), {OTHER: True}, {}),
        "cardiff_2030": (2030, 1, dict(age=20, employment_income=8000, **lone), {}, {}),
        "cardiff_2030_other": (2030, 1, dict(age=20, employment_income=8000, **lone), {OTHER: True}, {}),
        "temp_maid_2027": (2027, 0, dict(is_blind=True, employment_income=7100), {"in_specified_or_temporary_accommodation": True}, {}),
        "cap_maid_2024": (2024, 0, dict(esa_contrib_reported=4706), {}, {}),
    }
    lines = []
    for name, (year, area, facts, unit, home) in cases.items():
        y = lambda v: {year: v}
        row = []
        for entry, guard in ((-1, None), (0, None), (0, bare), (0, taper_only)):
            try:
                sim = Simulation(situation={
                    "people": {"a": {k: y(v) for k, v in {**gap, **facts}.items()}},
                    "benunits": {"f": {"members": ["a"], **{k: y(v) for k, v in dict(claims_universal_credit=False, housing_benefit_shares_accommodation=False, **unit).items()}}},
                    "households": {"h": {"members": ["a"], **{k: y(v) for k, v in dict(region=AREAS[area][0], brma=AREAS[area][1], tenure_type="RENT_PRIVATELY", rent=21000, **{COUNT: entry}, **home).items()}}}})
                use(sim, guard, year)
                row.append(f"{float(sim.calculate(HB, year)[0]):.2f}")
                row.append(f"whd={float(sim.calculate('warm_home_discount', year)[0]):.2f}")
                if entry:
                    row += [f"{n[-9:]}={float(sim.calculate(n, year)[0]):.2f}" for n in ("housing_benefit_applicable_income", "housing_benefit_applicable_amount", "carers_allowance", "housing_benefit_LHA_rate")]
            except Exception as error:
                row.append(f"{type(error).__name__} {str(error)[:90]}")
        lines.append(f"%{name}% " + " ".join(row))
    pytest.fail("\n" + "\n".join(lines), pytrace=False)
