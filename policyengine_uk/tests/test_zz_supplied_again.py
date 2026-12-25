"""Throwaway check, not for merging: drawn homes, nobody a patient, each input supplied."""

import hashlib
import time

import numpy as np
import pytest

from policyengine_uk import Simulation

HOMES = 150
YEARS = [2022, 2030]
LIMIT = 520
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



NAMES = ['LHA_additional_bedrooms', 'age', 'benunit_contains_household_head', 'benunit_is_rent_liable', 'child_benefit', 'child_benefit_respective_amount', 'child_tax_credit', 'claimant_or_partner_esa_income', 'claimant_or_partner_jsa_income', 'claims_universal_credit', 'council_tax_reduction_applicable_amount', 'council_tax_reduction_applicable_income', 'council_tax_reduction_applicant_has_non_dep_exemption', 'council_tax_reduction_assessable_capital', 'council_tax_reduction_claimant_benunit', 'council_tax_reduction_individual_non_dep_deduction_eligible', 'council_tax_reduction_joint_liability_share', 'council_tax_reduction_liable_person', 'council_tax_reduction_maximum_eligible_liability', 'council_tax_reduction_non_dep_deduction_exempt', 'council_tax_reduction_non_dep_gross_income', 'council_tax_reduction_pensioner', 'council_tax_reduction_relevant_income_based_benefit', 'council_tax_reduction_universal_credit_award', 'country', 'dividend_income', 'employment_income', 'housing_benefit_LHA_additional_bedrooms', 'housing_benefit_LHA_cannot_share_bedrooms', 'housing_benefit_has_non_dependant', 'housing_benefit_individual_non_dep_deduction_eligible', 'housing_benefit_non_dep_deduction_exempt', 'housing_benefit_severe_disability_premium_applies', 'income_support', 'individual_savings_account_dividend_income', 'is_adult', 'is_away_on_armed_forces_operations', 'is_benefit_unit_non_dependant_for_council_tax_reduction', 'is_benefit_unit_non_dependant_for_legacy_benefits', 'is_benefit_unit_non_dependant_for_universal_credit', 'is_benunit_head', 'is_blind', 'is_child', 'is_child_for_universal_credit', 'is_child_or_qualifying_young_person_for_child_benefit', 'is_child_or_qualifying_young_person_for_universal_credit', 'is_child_or_young_person_for_legacy_benefits', 'is_child_or_young_person_placed_with_family', 'is_claimant_or_partner', 'is_couple', 'is_housing_benefit_qualifying_parent_or_carer', 'is_housing_benefit_young_individual', 'is_lha_foster_child', 'is_lha_shared_accommodation_rate_specified_renter', 'is_liable_for_household_rent', 'is_lone_parent', 'is_male', 'is_member_of_couple_who_cannot_share_bedroom', 'is_non_dependant_of_household_head', 'is_on_income_based_jsa', 'is_on_income_related_esa', 'is_on_income_support', 'is_on_pension_credit', 'is_qualifying_young_person_for_universal_credit', 'is_resolved_household_head', 'is_responsible_for_child_or_qualifying_young_person_for_universal_credit', 'is_responsible_for_child_or_young_person_for_legacy_benefits', 'is_responsible_for_child_or_young_person_for_uc_or_housing_benefit', 'is_single_person', 'is_uc_assessed_claimant', 'is_uc_eligible', 'is_uc_non_dependant_of_household_head', 'lha_renter_has_non_dependant', 'meets_lha_overnight_care_condition', 'non_dependant_normally_resides_with', 'num_bedrooms', 'pension_credit', 'private_pension_income', 'property_income_after_finance_costs', 'savings_interest_income', 'self_employment_income', 'spousal_maintenance_income', 'state_pension', 'tax_free_savings_income', 'uc_deductions', 'uc_earned_income_before_work_allowance', 'uc_householder_rent_is_allowed', 'uc_individual_earned_income', 'uc_individual_non_dep_deduction_eligible', 'uc_is_ineligible_partner', 'uc_maximum_amount', 'uc_non_dep_deduction_exempt', 'uc_non_dependants_counted', 'uc_unearned_income', 'universal_credit', 'universal_credit_pre_benefit_cap', 'weekly_hours', 'working_tax_credit', 'would_claim_child_benefit', 'would_claim_council_tax_reduction']
MODES = ["all_true", "all_false", "some_true", "some_false"]
GROUPS = 12


def supply(sim, name, year, rng):
    """Supply a yes-or-no variable. In each home: yes for all, no for all, yes
    or no for one member or family, or what the model works out."""
    variable = sim.tax_benefit_system.variables[name]
    population = sim.populations[variable.entity.key]
    n = population.count
    clone = sim.clone(clone_tax_benefit_system=False)
    value = np.asarray(clone.calculate(name, year)).astype(bool)
    if variable.entity.key == "household":
        home = np.arange(n)
    elif variable.entity.key == "person":
        home = np.asarray(sim.populations["household"].members_entity_id)
    else:
        ids = np.asarray(sim.populations["benunit"].members_entity_id)
        home = np.zeros(n, dtype=int)
        home[ids] = np.asarray(sim.populations["household"].members_entity_id)
    mode = rng.integers(0, 5, home.max() + 1)[home]
    one = rng.random(n)
    top = np.zeros(home.max() + 1)
    np.maximum.at(top, home, one)
    one = one == top[home]
    value = np.where((mode == 0) | ((mode == 2) & one), True, value)
    value = np.where((mode == 1) | ((mode == 3) & one), False, value)
    sim.set_input(name, year, value)


def supply_number(sim, name, year, rng):
    """Supply a number. In each home: nothing for all, one more for all, nothing
    or one more for one member or family, or what the model works out."""
    variable = sim.tax_benefit_system.variables[name]
    population = sim.populations[variable.entity.key]
    n = population.count
    clone = sim.clone(clone_tax_benefit_system=False)
    value = np.asarray(clone.calculate(name, year))
    pick = rng.integers(0, 5, n)
    new = np.where(pick <= 1, 0, value)
    step = 1 if np.abs(value).max() < 20 else 1_000
    new = np.where(pick == 2, value + step, new)
    sim.set_input(name, year, new.astype(value.dtype))


def digest(sim, year):
    h, errors = hashlib.sha256(), 0
    for name in sorted(sim.tax_benefit_system.variables):
        if name == "is_hospital_patient_for_over_52_weeks":
            continue
        variable = sim.tax_benefit_system.variables[name]
        when = f"{year}-01" if str(variable.definition_period) == "month" else year
        try:
            a = np.asarray(sim.calculate(name, when))
            data = repr(a.tolist()).encode() if a.dtype.kind in "OSU" else a.tobytes()
        except Exception as e:
            errors += 1
            data = type(e).__name__.encode()
        h.update(name.encode() + data)
    return h.hexdigest()[:6], errors



ENUMS = [
    "tenure_type",
    "country",
    "gender",
    "current_education",
    "non_dependant_normally_resides_with",
    "LHA_category",
    "housing_benefit_LHA_category",
]
REFORMS = {
    2022: None,
    2030: {"gov.dwp.LHA.shared_accommodation_age_threshold": {"2030-01-01.2030-12-31": 45}},
}


def supply_enum(sim, name, year, rng):
    variable = sim.tax_benefit_system.variables[name]
    n = sim.populations[variable.entity.key].count
    clone = sim.clone(clone_tax_benefit_system=False)
    value = clone.calculate(name, year)
    value = np.asarray(value).astype(str)
    names = [m.name for m in variable.possible_values]
    new = np.where(rng.random(n) < 0.5, rng.choice(names, n), value)
    sim.set_input(name, year, new)


@pytest.mark.parametrize("group", range(7))
@pytest.mark.parametrize("year", YEARS)
def test_supplied(year, group):
    rng = np.random.default_rng([99, year])
    homes = [draw(rng) for _ in range(HOMES)]
    base, _, _ = simulate(homes, year, "home")
    every = base.tax_benefit_system.variables
    if REFORMS[year]:
        for path, values in REFORMS[year].items():
            node = base.tax_benefit_system.parameters
            for part in path.split("."):
                node = getattr(node, part)
            node.update(start=__import__("policyengine_core.periods", fromlist=["x"]).instant(f"{year}-01-01"), value=45)
        base.tax_benefit_system.reset_parameter_caches()
    bools = [n for n in NAMES if n in every and every[n].value_type is bool]
    out, errors = [], 0
    for i in range(3):
        rng = np.random.default_rng([7, year, group, i])
        sim = base.clone(clone_tax_benefit_system=False)
        used = []
        if i == 0:
            supply_enum(sim, ENUMS[group], year, rng)
            used.append(ENUMS[group])
        else:
            used = [str(x) for x in rng.choice(bools, 5, replace=False)]
            used.append("is_responsible_for_child_or_young_person_for_legacy_benefits")
            for n in dict.fromkeys(used):
                supply(sim, n, year, rng)
            supply_enum(sim, str(rng.choice(ENUMS[:5])), year, rng)
        d, e = digest(sim, year)
        errors += e
        out.append(f"{d}/{e}")
    raise AssertionError(f"DIGEST {year} g{group} " + " ".join(out))
