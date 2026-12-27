"""Throwaway comparison. Made-up homes only."""

import base64
import hashlib
import json
import zlib
from random import Random

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

COUNT = "housing_benefit_unused_bedrooms"
OTHER = "has_other_housing_benefit_shared_rate_exemption"
NEW = COUNT in system.variables
AREAS = [("SOUTH_EAST", "MAIDSTONE"), ("WALES", "CARDIFF"), ("SCOTLAND", "LOTHIAN"), ("NORTHERN_IRELAND", "BELFAST")]
CHILD = {**{y: 66.90 for y in range(2015, 2020)}, 2020: 68.27, 2021: 68.60, 2022: 70.80, 2023: 77.78, 2024: 83.24, 2025: 84.66}
WORK = {**{y: 29.05 for y in range(2015, 2020)}, 2020: 29.55, 2021: 29.70, 2022: 30.60, 2023: 33.70, 2024: 35.95, 2025: 36.55}
SUPPORT = {2015: 36.20, 2016: 36.20, 2017: 36.55, 2018: 37.65, 2019: 38.55, 2020: 39.20, 2021: 39.40, 2022: 40.60, 2023: 44.70, 2024: 47.70, 2025: 48.50}
RESULTS = [
    "housing_benefit_LHA_rate", "housing_benefit", "housing_benefit_benefit_cap_reduction", "best_start_grant", "best_start_foods",
    "universal_credit", "pension_credit", "council_tax_benefit", "scottish_benefit_cap_mitigation",
    "northern_ireland_benefit_cap_payment", "income_tax", "national_insurance", "warm_home_discount",
    "housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms", "is_housing_benefit_young_individual",
    "is_housing_benefit_qualifying_parent_or_carer",
]


def pick(rng, carer):
    region, brma = rng.choice(AREAS)
    kind = rng.choice(["placed", "placed", "adopt", "gap", "gap", "leaver"]) if carer else rng.choice(["none"] * 5 + ["gap", "placed"])
    age = rng.choice([19, 22, 24, 27, 31, 34, 35, 40, 48, 55, 60, 68, 72, 80])
    couple = rng.random() < 0.3
    own = [(rng.choice([0, 3, 7, 9, 10, 13, 15, 17]), rng.random() < 0.5) for _ in range(rng.choice([0, 0, 1, 2]) if 24 < age < 61 else 0)]
    placed = {"placed": [(rng.choice([2, 6, 11, 15, 16, 17]), rng.random() < 0.5) for _ in range(rng.choice([1, 1, 2]))],
              "adopt": [(rng.choice([1, 4, 8]), True)], "leaver": [(rng.choice([16, 17]), True)]}.get(kind, [])
    need = rng.choice(["", "", "", "", "esa", "pip", "pipflag", "dla"]) if age < 66 else rng.choice(["", "", "pip"])
    return dict(
        region=region, brma=brma, kind=kind, age=age, couple=couple, own=own, placed=placed, need=need,
        care=rng.choice(["", "", "", "claimant", "placed", "own"]),
        guest=rng.choice(["", "", "", "", "grown", "lodger"]),
        uc=age < 66 and rng.random() < (0.12 if carer else 0.35),
        tenure=rng.choice(["RENT_PRIVATELY"] * 6 + ["RENT_FROM_COUNCIL", "RENT_FROM_HA"]) if carer else rng.choice(["RENT_PRIVATELY"] * 3 + ["RENT_FROM_COUNCIL", "RENT_FROM_HA", "OWNED_OUTRIGHT"]),
        pay=0 if need == "esa" else rng.choice([0, 0, 0, 6000, 9000, 12500, 14500, 18000, 24000]),
        trade=rng.choice([0, 0, 0, 0, -1500, 5000]) if need != "esa" else 0,
        pension=rng.choice([0, 3000, 9000]) if age > 65 else 0,
        esa=rng.choice([4000, 7200, 9000]) if need == "esa" else 0,
        savings=rng.choice([0, 0, 0, 5000, 9000, 14000]),
        rent=rng.choice([4500, 7000, 9000, 11000, 14000, 21000, 30000]), beds=rng.choice([1, 2, 3, 4]),
        student=age < 28 and rng.random() < 0.2, pregnant=rng.random() < 0.15 and age < 45,
        other=bool(carer and age < 35 and not couple and not own and rng.random() < 0.25),
    )


def build(homes, year, entries, law=None):
    y = lambda v: {year: v}
    people, units, places = {}, {}, {}
    for i, h in enumerate(homes):
        ids = []

        def add(name, **facts):
            base = dict(
                is_household_head=False, is_claimant_or_partner=False, is_male=False, employment_income=0, self_employment_income=0,
                private_pension_income=0, is_looked_after_by_local_authority=False, is_placed_for_adoption=False,
                is_excluded_from_benefits_under_leaving_care_act=False,
                is_housing_benefit_approved_foster_parent_without_placement=False, is_approved_foster_parent_without_placement=False,
                dla_sc_middle_plus=False, has_non_resident_overnight_carer=False, housing_benefit_reported=0, esa_contrib_reported=0,
                esa_includes_support_component=False, pip_m_category="NONE", dla_m_category="NONE", is_disabled_for_benefits=False,
                current_education="NOT_IN_EDUCATION", best_start_pregnancy_weeks=0, best_start_foods_pregnancy_paid_weeks=0,
                is_blind=False, is_entitled_to_carer_benefit=False,
            )
            base.update(facts)
            people[f"{name}{i}"] = {k: y(v) for k, v in base.items()}
            ids.append(f"{name}{i}")

        gap, need = h["kind"] == "gap", h["need"]
        add("claimant", age=h["age"], is_household_head=True, is_claimant_or_partner=True, employment_income=h["pay"],
            self_employment_income=h["trade"], private_pension_income=h["pension"], housing_benefit_reported=0 if h["uc"] else 1,
            is_housing_benefit_approved_foster_parent_without_placement=gap, is_approved_foster_parent_without_placement=gap,
            dla_sc_middle_plus=h["care"] == "claimant", has_non_resident_overnight_carer=h["care"] == "claimant",
            esa_contrib_reported=h["esa"], esa_includes_support_component=need == "esa",
            pip_m_category="STANDARD" if need in ("pip", "pipflag") else "NONE", dla_m_category="HIGHER" if need == "dla" else "NONE",
            is_disabled_for_benefits=need == "pipflag" or bool(law is not None and need in ("pip", "dla", "blind") and h["age"] < 66),
            best_start_pregnancy_weeks=26 if h["pregnant"] else 0, best_start_foods_pregnancy_paid_weeks=20 if h["pregnant"] else 0,
            is_blind=need == "blind", is_entitled_to_carer_benefit=need == "carer",
            current_education="TERTIARY" if h["student"] else "NOT_IN_EDUCATION")
        if h["couple"]:
            add("partner", age=h["age"], is_claimant_or_partner=True, is_male=True)
        for group in ("own", "placed"):
            for j, (a, m) in enumerate(h[group]):
                c = h["care"] == group and j == 0
                add(f"{group}{j}_", age=a, is_male=m, dla_sc_middle_plus=c, has_non_resident_overnight_carer=c,
                    is_looked_after_by_local_authority=group == "placed" and h["kind"] != "adopt", is_placed_for_adoption=group == "placed" and h["kind"] == "adopt",
                    is_excluded_from_benefits_under_leaving_care_act=group == "placed" and h["kind"] == "leaver",
                    current_education="UPPER_SECONDARY" if a > 15 else "PRIMARY")
        unit = dict(claims_universal_credit=h["uc"], would_claim_uc=h["uc"], housing_benefit_shares_accommodation=False)
        if NEW and entries:
            unit[OTHER] = h["other"]
        if law is not None:
            unit["housing_benefit_LHA_category"] = law[0][i]
            if h["need"] == "carer":
                unit["housing_benefit_special_earnings_disregard_eligible"] = True
            if law[1] is not None:
                unit["housing_benefit_applicable_amount"] = float(law[1][i])
        units[f"family{i}"] = {"members": list(ids), **{k: y(v) for k, v in unit.items()}}
        extra = dict(claims_universal_credit=False, would_claim_uc=False, housing_benefit_shares_accommodation=False)
        if NEW and entries:
            extra[OTHER] = False
        if law is not None:
            extra["housing_benefit_LHA_category"] = "B"
            if law[1] is not None:
                extra["housing_benefit_applicable_amount"] = 0.0
        add("guest", age=30 if h["guest"] else 45, is_claimant_or_partner=True, employment_income=9000)
        guest = ids.pop()
        units[f"guest{i}"] = {"members": [guest], **{k: y(v) for k, v in extra.items()}}
        if h["guest"]:
            ids.append(guest)
        place = dict(region=h["region"], brma=h["brma"], tenure_type=h["tenure"], rent=h["rent"] if h["tenure"] != "OWNED_OUTRIGHT" else 0,
                     num_bedrooms=h["beds"], council_tax=1200, savings=h["savings"])
        if NEW and entries:
            place[COUNT] = h["entry"]
        places[f"home{i}"] = {"members": ids, **{k: y(v) for k, v in place.items()}}
        if not h["guest"]:
            place = dict(region=h["region"], brma=h["brma"], tenure_type="OWNED_OUTRIGHT", rent=0, num_bedrooms=1, council_tax=0, savings=0)
            if NEW and entries:
                place[COUNT] = -1
            places[f"away{i}"] = {"members": [guest], **{k: y(v) for k, v in place.items()}}
    return {"people": people, "benunits": units, "households": places}


def family(sim, name, year, homes):
    values = np.asarray(sim.calculate(name, year, map_to="benunit" if system.variables[name].entity.key != "benunit" else None), dtype=float) \
        if name != "housing_benefit_LHA_category" else np.array([getattr(c, "name", str(c)) for c in sim.calculate(name, year)])
    return values[::2]


def digest(sim, year):
    h = hashlib.sha256()
    for n in RESULTS:
        h.update(np.asarray(sim.calculate(n, year)).tobytes())
    return h.hexdigest()[:12]


def law_categories(homes, year, base):
    g = {n: family(base, n, year, homes) for n in ("housing_benefit_LHA_allowed_bedrooms", "housing_benefit_LHA_additional_bedrooms",
                                                  "housing_benefit_has_non_dependant", "housing_benefit_severe_disability_premium_applies")}
    out = []
    for i, h in enumerate(homes):
        ni = h["region"] == "NORTHERN_IRELAND"
        dated = year >= 2017 or not ni
        leaver = h["kind"] == "leaver"
        qualifies = h["kind"] in ("placed", "adopt", "gap") and h["entry"] != 0
        care = h["care"] == "claimant"
        if year >= 2017:
            care |= (h["care"] == "own" and bool(h["own"])) or (h["care"] == "placed" and bool(h["placed"]) and (qualifies or leaver))
        rooms = g["housing_benefit_LHA_allowed_bedrooms"][i] - g["housing_benefit_LHA_additional_bedrooms"][i] + care + (qualifies and dated) + leaver
        young = not h["couple"] and not h["own"] and h["age"] < 35 and h["care"] != "claimant" and not (qualifies and dated) and not h["other"]
        lodged = bool(g["housing_benefit_has_non_dependant"][i]) or leaver
        sdp = bool(g["housing_benefit_severe_disability_premium_applies"][i])
        out.append("A" if young and not lodged and not sdp else "BCDE"[min(int(round(rooms)), 4) - 1])
    return out


def say(h):
    return " ".join(f"{k}:{v}" for k, v in h.items() if v not in ("", 0, False, [], None) or k == "entry")



def compare(carers, year):
    out = {}
    none = Simulation(situation=build(carers, year, False))
    sim = Simulation(situation=build(carers, year, True))
    a = {n: family(none, n, year, carers) for n in RESULTS}
    b = {n: family(sim, n, year, carers) for n in RESULTS}
    out["moves"] = {n: [int((abs(b[n] - a[n]) > 0.004).sum()), round(float((b[n] - a[n]).min()), 2), round(float((b[n] - a[n]).max()), 2)]
                    for n in RESULTS if (abs(b[n] - a[n]) > 0.004).any()}
    cats = law_categories(carers, year, none)
    step = Simulation(situation=build(carers, year, False, law=(cats, None)))
    scale = float(system.parameters(f"{year}-04-30").gov.dwp.housing_benefit.allowances.single.older)
    part = lambda table, latest: table.get(year, latest * scale / float(system.parameters("2026-04-30").gov.dwp.housing_benefit.allowances.single.older))
    amounts = family(step, "housing_benefit_applicable_amount", year, carers) + np.array(
        [52 * (part(CHILD, 87.88) * len(h["own"]) + (part(SUPPORT, 50.35) if h["need"] == "esa" else part(WORK, 37.95) if h["need"] == "work" else 0)) for h in carers])
    law = family(Simulation(situation=build(carers, year, False, law=(cats, amounts))), "housing_benefit", year, carers)
    main, here = a["housing_benefit"], b["housing_benefit"]
    out["paid"] = int((main > 0).sum())
    out["private"] = sum(h["tenure"] == "RENT_PRIVATELY" for h in carers)
    out["zero"] = sum(h["entry"] == 0 for h in carers)
    moved = abs(here - main) > 0.01
    further = moved & (abs(here - law) > abs(main - law) + 0.01)
    out["further"], out["nearer"], out["at_law"] = int(further.sum()), int((moved & (abs(here - law) < abs(main - law) - 0.01)).sum()), int((moved & (abs(here - law) <= 0.02)).sum())
    out["kept_off_law"] = int((~moved & (abs(main - law) > 0.02)).sum())
    out["kinds"] = sorted({f"{h['kind']}{'+partner' if h['couple'] else ''}{'+own' if h['own'] else ''}" for h, m in zip(carers, moved) if m})
    out["areas"] = sorted({h["brma"] for h, m in zip(carers, moved) if m})
    out["show"] = [f"{say(carers[i])} main {main[i]:.2f} here {here[i]:.2f} law {law[i]:.2f}" for i in
                   list(np.flatnonzero(further)[:4]) + [int(np.argmin(here - main))]]
    rises = np.flatnonzero(here > main + 0.01)
    out["rises"] = [f"{say(carers[i])} main {main[i]:.2f} here {here[i]:.2f} law {law[i]:.2f}" for i in rises[:2]]
    return out


@pytest.mark.parametrize("year", range(2015, 2031))
def test_draw(year):
    rng = Random(f"foster-closing-{year}")
    general = [{**pick(rng, False), "entry": -1, "other": False} for _ in range(40)]
    carers = [{**pick(rng, True), "entry": rng.choice([0, 0, 0, 0, 0, 0, 1, -1])} for _ in range(60)]
    base = Simulation(situation=build(general + carers, year, False))
    out = dict(year=year, hash=digest(base, year))
    if NEW:
        blank = [{**h, "entry": -1, "other": False} for h in general + carers]
        out["entered_default"] = digest(Simulation(situation=build(blank, year, True)), year)
        out.update(compare(carers, year))
        kinds = {}
        for need in ("work", "blind", "carer"):
            rng = Random(f"foster-other-{need}-{year}")
            homes = []
            while len(homes) < 12:
                h = {**pick(rng, True), "need": need, "own": [], "uc": False, "entry": 0}
                if h["age"] < 66 and h["kind"] != "leaver" and h["tenure"] == "RENT_PRIVATELY":
                    h.update(pay=0 if need == "work" else rng.choice([9000, 14500, 18000]), trade=0, esa=rng.choice([5500, 7000]) if need == "work" else 0)
                    homes.append(h)
            got = compare(homes, year)
            kinds[need] = {k: got[k] for k in ("paid", "further", "nearer", "show")}
        out["kinds_apart"] = kinds
    text = base64.b64encode(zlib.compress(json.dumps(out).encode(), 9)).decode()
    pytest.fail("\n" + "\n".join(f"@{year}.{k // 370:02d}@" + text[k:k + 370] for k in range(0, len(text), 370)), pytrace=False)


def test_probe():
    lines = []
    homes = dict(
        wrag_cardiff_2015=(2015, "WALES", "CARDIFF", dict(esa_contrib_reported=5311.80, esa_includes_support_component=False)),
        wrag_cardiff_2024=(2024, "WALES", "CARDIFF", dict(esa_contrib_reported=6575.40, esa_includes_support_component=False)),
        wrag_belfast_2024=(2024, "NORTHERN_IRELAND", "BELFAST", dict(esa_contrib_reported=6575.40, esa_includes_support_component=False)),
        blind_maidstone_2024=(2024, "SOUTH_EAST", "MAIDSTONE", dict(employment_income=14500, is_blind=True)),
        afip_belfast_2024=(2024, "NORTHERN_IRELAND", "BELFAST", dict(employment_income=14500, armed_forces_independence_payment=9000)),
        carer_belfast_2024=(2024, "NORTHERN_IRELAND", "BELFAST", dict(employment_income=14500, is_entitled_to_carer_benefit=True)),
        pip_maidstone_2024=(2024, "SOUTH_EAST", "MAIDSTONE", dict(employment_income=14500, pip_m_category="STANDARD")),
        flag_maidstone_2024=(2024, "SOUTH_EAST", "MAIDSTONE", dict(employment_income=14500, is_disabled_for_benefits=True)),
    )
    for name, (year, region, brma, facts) in homes.items():
        row = []
        for entry in (-1, 0):
            y = lambda v: {year: v}
            try:
                sim = Simulation(situation={
                    "people": {"a": {k: y(v) for k, v in dict(age=40, is_household_head=True, housing_benefit_reported=1,
                                                             is_housing_benefit_approved_foster_parent_without_placement=True, **facts).items()}},
                    "benunits": {"f": {"members": ["a"], "claims_universal_credit": y(False), "housing_benefit_shares_accommodation": y(False)}},
                    "households": {"h": {"members": ["a"], "region": y(region), "brma": y(brma), "tenure_type": y("RENT_PRIVATELY"), "rent": y(21000), **({COUNT: y(entry)} if NEW else {})}}})
                row.append(" ".join(f"{sim.calculate(n, year)[0]:.2f}" for n in ("housing_benefit", "housing_benefit_applicable_income", "housing_benefit_applicable_amount", "housing_benefit_LHA_rate")))
            except Exception as error:
                row.append(f"{type(error).__name__} {str(error)[:120]}")
        lines.append(f"{name}: none {row[0]} | zero {row[1]}")
    pytest.fail("\n".join(lines), pytrace=False)
