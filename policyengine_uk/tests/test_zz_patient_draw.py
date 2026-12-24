"""Throwaway check, not for merging: drawn homes with one patient."""

import hashlib
import os

import numpy as np
import pytest

from policyengine_uk import Simulation

HOMES = 700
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


def removable(home):
    f, i = home["patient"]
    return not home["families"][f]["people"][i]["is_household_head"]


def simulate(homes, year, mode):
    people, units, households = {}, {}, {}
    names = []
    for h, home in enumerate(homes):
        members = []
        for f, fam in enumerate(home["families"]):
            ids, couple = [], fam["couple"]
            for i, facts in enumerate(fam["people"]):
                patient = home["patient"] == (f, i)
                if mode == "removed" and patient and removable(home):
                    couple = couple and not facts["is_claimant_or_partner"]
                    continue
                pid = f"h{h}_f{f}_p{i}"
                people[pid] = {k: {year: v} for k, v in facts.items()}
                if mode == "removed" and fam["role"] == "lodger" and i == 1:
                    if home["patient"] == (f, 0) and facts["is_claimant_or_partner"]:
                        people[pid]["rent_paid_as_lodger"] = {year: 4_000.0}
                if mode == "patient":
                    people[pid]["is_hospital_patient_for_over_52_weeks"] = {
                        year: patient
                    }
                ids.append(pid)
            if not ids:
                continue
            unit = f"h{h}_f{f}"
            names.append(unit)
            units[unit] = {
                "members": ids,
                "is_couple": {year: couple},
                "would_claim_uc": {year: fam["uc"]},
                "claims_all_entitled_benefits": {year: False},
                "liable_for_share_of_household_rent": {year: fam["role"] == "sharer"},
                **{z: {year: 0.0} for z in ZERO},
            }
            members += ids
        country, region, authority = home["area"]
        rented = home["tenure"] != "OWNED_OUTRIGHT"
        households[f"h{h}"] = {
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
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": households}
    )
    return sim, names, list(people)


def values(sim, names, variables, year):
    out = {}
    for v in variables:
        a = sim.calculate(v, year)
        a = np.asarray(getattr(a, "values", a))
        out[v] = {
            n: (str(x) if a.dtype.kind in "OSU" else round(float(x), 2))
            for n, x in zip(names, a)
        }
    return out


def drawn(year):
    rng = np.random.default_rng(3258 + year)
    return [draw(rng) for _ in range(HOMES)]


@pytest.mark.parametrize("year", [2018, 2023, 2026])
def test_patient(year):
    homes = drawn(year)
    everything = HB + UC + CTR + AWARDS
    a = values(*simulate(homes, year, "patient")[:2], everything, year)
    base, names, ids = simulate(homes, year, "home")
    b = values(base, names, everything, year)
    c = values(*simulate(homes, year, "removed")[:2], HB + UC + CTR, year)

    def flags(variable):
        return dict(zip(ids, np.asarray(base.calculate(variable, year))))

    uc_claimant = flags("is_uc_assessed_claimant")
    foster = flags("is_lha_foster_child")
    ctr_non_dep = flags("council_tax_reduction_individual_non_dep_deduction_eligible")
    wrong, compared, moved = [], 0, 0
    for h, home in enumerate(homes):
        pf, pi = home["patient"]
        fam = home["families"][pf]
        p = fam["people"][pi]
        pid = f"h{h}_f{pf}_p{pi}"
        liable = fam["role"] in ("head", "sharer")
        hb_own = (
            p["is_claimant_or_partner"]
            or p["is_child_or_qualifying_young_person_for_child_benefit"]
        )
        uc_own = (
            uc_claimant[pid]
            or p["age"] < 16
            or p["is_qualifying_young_person_for_universal_credit"]
        )
        orphans = (
            fam["role"] == "lodger"
            and pi == 0
            and not fam["couple"]
            and len(fam["people"]) > 1
        )
        for f, _ in enumerate(home["families"]):
            unit = f"h{h}_f{f}"
            same = f == pf
            own = {
                "hb": hb_own and (same or liable),
                "uc": (uc_own and (same or liable)) or (same and foster[pid]),
                "ctr": not ctr_non_dep[pid],
            }
            for scheme, variables in (("hb", HB), ("uc", UC), ("ctr", CTR)):
                if not own[scheme] and (not removable(home) or unit not in c[HB[0]]):
                    continue
                if not own[scheme] and orphans:
                    continue
                for v in variables:
                    if v == "lha_renter_has_non_dependant" and foster[pid] and same:
                        continue
                    want = (b if own[scheme] else c)[v][unit]
                    got = a[v][unit]
                    compared += 1
                    moved += got != b[v][unit]
                    if got != want and not (
                        isinstance(got, float) and abs(got - want) < 0.02
                    ):
                        wrong.append(
                            (v, unit, got, want, b[v][unit], scheme, own[scheme])
                        )
    shown = [x for x in wrong[:: max(1, len(wrong) // 12)]]
    detail = "\n".join(
        f"{x} patient={homes[int(x[1].split('_')[0][1:])]['patient']} "
        + " / ".join(
            f["role"]
            + ("+uc" if f["uc"] else "")
            + str(
                [
                    (
                        q["age"],
                        "C" * q["is_claimant_or_partner"]
                        + "H" * q["is_household_head"]
                        + "b" * q["is_child_or_qualifying_young_person_for_child_benefit"]
                        + "u" * q["is_qualifying_young_person_for_universal_credit"]
                        + "L" * q["is_looked_after_by_local_authority"],
                    )
                    for q in f["people"]
                ]
            )
            for f in homes[int(x[1].split("_")[0][1:])]["families"]
        )
        for x in shown
    )
    counts = {}
    for x in wrong:
        counts[x[0]] = counts.get(x[0], 0) + 1
    if os.environ.get("ZZ_ALWAYS", "1") == "1" or wrong:
        raise AssertionError(
            f"RESULT {year}: compared {compared}, moved {moved}, wrong {counts}\n{detail}"
        )


@pytest.mark.parametrize("year", [2018, 2026])
def test_digest_at_home(year):
    """Nobody is a patient: compare the hashes with the parent commit's."""
    sim, names, _ = simulate(drawn(year), year, "home")
    v = values(sim, names, HB + UC + CTR + AWARDS, year)
    text = " ".join(
        hashlib.sha256(repr(sorted(v[k].items())).encode()).hexdigest()[:6] for k in v
    )
    raise AssertionError(f"DIGEST {year}: {text}")
