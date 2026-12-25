"""Throwaway check, not for merging: drawn homes with several patients."""

import hashlib
import os

import numpy as np
import pytest

from policyengine_uk import Simulation

HOMES = 450
AREAS = [
    ("ENGLAND", "SOUTH_EAST", "MAIDSTONE"),
    ("SCOTLAND", "SCOTLAND", "GLASGOW_CITY"),
    ("WALES", "WALES", "CARDIFF"),
    ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
    ("ENGLAND", "LONDON", "MERTON"),
    ("ENGLAND", "LONDON", "KINGSTON_UPON_THAMES"),
    ("ENGLAND", "LONDON", "NEWHAM"),
    ("ENGLAND", "LONDON", "WESTMINSTER"),
    ("ENGLAND", "SOUTH_EAST", "OXFORD"),
]
HB = [
    "housing_benefit_LHA_allowed_bedrooms",
    "housing_benefit_LHA_additional_bedrooms",
    "housing_benefit_LHA_cannot_share_bedrooms",
    "housing_benefit_has_non_dependant",
    "housing_benefit_severe_disability_premium_applies",
    "housing_benefit_LHA_category",
    "housing_benefit_non_dep_deductions",
]
UC = [
    "LHA_allowed_bedrooms",
    "LHA_additional_bedrooms",
    "lha_renter_has_non_dependant",
    "LHA_category",
    "uc_non_dep_deductions",
]
CTR = ["council_tax_reduction_non_dep_deductions"] + [
    f"{c}_council_tax_reduction_non_dep_deductions"
    for c in ("merton", "kingston_upon_thames", "newham", "oxford", "westminster")
]
AWARDS = ["housing_benefit", "universal_credit", "council_tax_reduction"]
ZERO = [
    "child_tax_credit",
    "working_tax_credit",
    "child_benefit",
    "income_support",
    "jsa_income",
    "esa_income",
    "pension_credit",
    "universal_credit_pre_benefit_cap",
]


def person(rng, age, claimant):
    teen = (not claimant) and 16 <= age <= 19
    cb = age < 16 or (teen and rng.random() < 0.5)
    uc = teen and cb and rng.random() < 0.6
    hours = int(rng.choice([0, 0, 10, 20, 35])) if age >= 16 else 0
    return dict(
        age=int(age),
        is_claimant_or_partner=bool(claimant),
        is_household_head=False,
        current_education="NOT_IN_EDUCATION" if age >= 16 else "PRIMARY",
        is_child_or_qualifying_young_person_for_child_benefit=bool(cb and not claimant),
        is_qualifying_young_person_for_universal_credit=bool(uc),
        is_looked_after_by_local_authority=bool(
            (not claimant) and age < 18 and rng.random() < 0.3
        ),
        meets_lha_overnight_care_condition=bool(rng.random() < 0.15),
        is_child_who_cannot_share_bedroom=bool(age < 16 and rng.random() < 0.2),
        weekly_hours=hours,
        employment_income=float(hours * 52 * rng.integers(12, 30)),
        pip_dl=float(rng.choice([0, 0, 0, 0, 3_988.40])),
        rent_paid_as_lodger=0.0,
    )


def family(rng, role):
    age = int(rng.integers(16 if role == "other" else 18, 81))
    people = [person(rng, age, True)]
    couple = rng.random() < 0.4
    if couple:
        people.append(person(rng, max(16, min(80, age + rng.integers(-5, 6))), True))
    for _ in range(int(rng.choice([0, 0, 1, 1, 2]))):
        people.append(person(rng, int(rng.integers(0, 36)), False))
    if role == "lodger":
        people[0]["rent_paid_as_lodger"] = 4_000.0
    return dict(
        role=role, couple=bool(couple), people=people, uc=bool(rng.random() < 0.6)
    )


def draw(rng):
    head = family(rng, "head")
    if rng.random() < 0.3:
        head = dict(role="head", couple=False, uc=True, people=[person(rng, int(rng.integers(18, 35)), True), person(rng, int(rng.integers(16, 20)), False)])
    if rng.random() < 0.25:  # an older head who is not the unit's claimant
        head["people"].append(person(rng, int(rng.integers(62, 81)), False))
        head["people"][-1]["is_household_head"] = True
        head["people"][-1]["is_looked_after_by_local_authority"] = False
    else:
        head["people"][0]["is_household_head"] = True
    roles = rng.choice(["other", "other", "sharer", "lodger"], int(rng.integers(0, 3)))
    families = [head] + [family(rng, str(r)) for r in roles]
    where = [(f, i) for f, x in enumerate(families) for i in range(len(x["people"]))]
    patient = where[int(rng.integers(len(where)))]
    # A couple's joint income still sets the band, so the patient has none.
    families[patient[0]]["people"][patient[1]].update(
        weekly_hours=0, employment_income=0.0
    )
    return dict(
        families=families,
        patient=patient,
        area=AREAS[int(rng.integers(len(AREAS)))],
        tenure=str(rng.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])),
        rent=float(rng.integers(4_000, 24_000)),
        bedrooms=int(rng.choice([0, 0, 3, 6])),
    )



RES = ["EVERY_JOINT_OCCUPIER", "HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]
LEGACY = "is_responsible_for_child_or_young_person_for_legacy_benefits"
FLAG = "is_hospital_patient_for_over_52_weeks"


def drawn(year):
    rng = np.random.default_rng(year + 500)
    homes = []
    for _ in range(HOMES):
        home = draw(rng)
        home["res"] = [str(rng.choice(RES)) for _ in home["families"]]
        away = set()
        for f, fam in enumerate(home["families"]):
            for i, q in enumerate(fam["people"]):
                if rng.random() < 0.4:
                    away.add((f, i))
                    q.update(weekly_hours=0, employment_income=0.0)
        home["away"] = away
        home["answers"] = [bool(rng.random() < 0.5) for _ in home["families"]]
        homes.append(home)
    return homes


def build(homes, year, plan, supplied=False, change=None):
    """plan: (key, home, flagged people, removed people)."""
    people, units, households, names = {}, {}, {}, []
    for key, h, flagged, gone in plan:
        home, members = homes[h], []
        for f, fam in enumerate(home["families"]):
            ids, couple = [], fam["couple"]
            for i, facts in enumerate(fam["people"]):
                if (f, i) in gone:
                    couple = couple and not facts["is_claimant_or_partner"]
                    continue
                pid = f"{key}_f{f}_p{i}"
                people[pid] = {k: {year: v} for k, v in facts.items()}
                if fam["role"] == "lodger" and i == 1 and (f, 0) in gone:
                    if facts["is_claimant_or_partner"]:
                        people[pid]["rent_paid_as_lodger"] = {year: 4_000.0}
                if flagged is not None:
                    people[pid][FLAG] = {year: (f, i) in flagged}
                ids.append(pid)
            if not ids:
                continue
            unit = f"{key}_f{f}"
            names.append(unit)
            units[unit] = {
                "members": ids,
                "is_couple": {year: couple},
                "would_claim_uc": {year: fam["uc"]},
                "claims_all_entitled_benefits": {year: False},
                "liable_for_share_of_household_rent": {year: fam["role"] == "sharer"},
                "non_dependant_normally_resides_with": {year: home["res"][f]},
                **{z: {year: 0.0} for z in ZERO},
            }
            if supplied:
                answer = home["answers"][f]
                if change and (key, f) in change:
                    answer = answer and change[(key, f)]
                units[unit][LEGACY] = {year: bool(answer)}
            members += ids
        country, region, authority = home["area"]
        rented = home["tenure"] != "OWNED_OUTRIGHT"
        households[key] = {
            "members": members,
            "country": {year: country},
            "region": {year: region},
            "local_authority": {year: authority},
            "tenure_type": {year: home["tenure"]},
            "rent": {year: home["rent"] if rented else 0.0},
            "council_tax": {year: 2_000.0},
            "num_bedrooms": {year: home["bedrooms"]},
            "savings": {year: 0.0},
        }
    s = Simulation(
        situation={"people": people, "benunits": units, "households": households}
    )
    return s, names, list(people)


def values(s, names, variables, year):
    out = {}
    for v in variables:
        a = s.calculate(v, year)
        a = np.asarray(getattr(a, "values", a))
        out[v] = {
            n: (str(x) if a.dtype.kind in "OSU" else round(float(x), 2))
            for n, x in zip(names, a)
        }
    return out


SCHEMES = {"hb": HB, "uc": UC, "ctr": CTR}


@pytest.mark.parametrize("supplied", [False, True])
@pytest.mark.parametrize("year", [2019, 2026])
def test_several(year, supplied):
    homes = drawn(year)
    base, names, ids = build(
        homes, year, [(f"h{h}", h, None, set()) for h in range(HOMES)], supplied
    )

    def flags(variable):
        return dict(zip(ids, np.asarray(base.calculate(variable, year))))

    claimant = flags("is_uc_assessed_claimant")
    foster = flags("is_lha_foster_child")
    ctr = flags("council_tax_reduction_individual_non_dep_deduction_eligible")
    s, n, _ = build(homes, year, [(f"h{h}", h, homes[h]["away"], set()) for h in range(HOMES)], supplied)
    got = values(s, n, HB + UC + CTR, year)
    before = values(base, names, HB + UC + CTR, year)
    plan, wanted, skipped, change = [], [], 0, {}
    young_person = flags("is_child_or_young_person_for_legacy_benefits")
    for h, home in enumerate(homes):
        for f, fam in enumerate(home["families"]):
            for scheme in SCHEMES:
                gone = set()
                for pf, pi in home["away"]:
                    q = home["families"][pf]["people"][pi]
                    pid = f"h{h}_f{pf}_p{pi}"
                    near = pf == f or home["families"][pf]["role"] in ("head", "sharer")
                    if scheme == "hb":
                        own = near and (
                            q["is_claimant_or_partner"]
                            or q["is_child_or_qualifying_young_person_for_child_benefit"]
                        )
                    elif scheme == "uc":
                        own = near and (
                            claimant[pid]
                            or q["age"] < 16
                            or q["is_qualifying_young_person_for_universal_credit"]
                        )
                        own = own or (pf == f and foster[pid])
                    else:
                        own = not ctr[pid]
                    if not own:
                        gone.add((pf, pi))
                bad = any(home["families"][a]["people"][b]["is_household_head"] for a, b in gone)
                for a, other in enumerate(home["families"]):
                    adults = {(a, b) for b, q in enumerate(other["people"]) if q["is_claimant_or_partner"]}
                    everyone = {(a, b) for b in range(len(other["people"]))}
                    if other["role"] == "lodger" and adults <= gone and not everyone <= gone:
                        bad = True  # nobody is left to be the lodger
                if bad:
                    skipped += 1
                    continue
                key = f"w{h}x{f}{scheme}"
                plan.append((key, h, None, gone))
                listed = [(f, i) for i in range(len(fam["people"])) if young_person[f"h{h}_f{f}_p{i}"]]
                if scheme == "uc" and listed and all(x in home["away"] for x in listed):
                    change[(key, f)] = False
                wanted.append((h, f, scheme, key))
    c = {}
    for start in range(0, len(plan), 900):
        s, n, _ = build(homes, year, plan[start : start + 900], supplied, change)
        part = values(s, n, HB + UC + CTR, year)
        for v in part:
            c.setdefault(v, {}).update(part[v])
    wrong, compared, moved, young = [], 0, 0, 0
    for h, f, scheme, key in wanted:
        unit, home = f"h{h}_f{f}", homes[h]
        if f"{key}_f{f}" not in c[HB[0]]:
            continue
        away = [(a, home["families"][a]["people"][b]) for a, b in home["away"]]
        for v in SCHEMES[scheme]:
            x, y = got[v][unit], c[v][f"{key}_f{f}"]
            if v == "lha_renter_has_non_dependant" and any(
                foster[f"h{h}_f{a}_p{b}"] and a == f for a, b in home["away"]
            ):
                continue
            compared += 1
            moved += x != before[v][unit]
            if x != y and not (isinstance(x, float) and abs(x - y) < 0.02):
                if v == "uc_non_dep_deductions" and any(q["age"] < 5 for _, q in away):
                    young += 1
                    continue
                wrong.append((v, unit, x, y, before[v][unit]))
    counts = {}
    for x in wrong:
        counts[x[0]] = counts.get(x[0], 0) + 1
    detail = []
    for x in wrong[:: max(1, len(wrong) // 10)]:
        home = homes[int(x[1].split("_")[0][1:])]
        detail.append(f"{x} {home['area'][2]} {home['tenure']} {home['res']}")
        for a, fam in enumerate(home["families"]):
            text = " ".join(
                f"{q['age']}"
                + "C" * q["is_claimant_or_partner"]
                + "H" * q["is_household_head"]
                + "b" * q["is_child_or_qualifying_young_person_for_child_benefit"]
                + "u" * q["is_qualifying_young_person_for_universal_credit"]
                + "L" * q["is_looked_after_by_local_authority"]
                + "o" * q["meets_lha_overnight_care_condition"]
                + "*" * ((a, b) in home["away"])
                for b, q in enumerate(fam["people"])
            )
            detail.append(f"   {fam['role']} uc={fam['uc']}: {text}")
    raise AssertionError(
        f"RESULT {year} supplied={supplied} gives way {len(change)}: compared {compared}, moved {moved}, skipped {skipped}, "
        f"under-5 {young}, wrong {counts}\n" + "\n".join(detail)
    )
