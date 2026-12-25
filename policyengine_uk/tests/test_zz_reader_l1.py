"""Throwaway: made-up homes, each listed in two orders. Prints results, always fails."""
import json

import numpy as np
import pytest

from policyengine_uk import Simulation

REG = ["LONDON", "NORTH_WEST", "WALES", "SCOTLAND", "SCOTLAND", "NORTHERN_IRELAND"]
PERSON = {
    "CA": "carers_allowance", "CSP": "carer_support_payment", "ent": "is_entitled_to_carer_benefit",
    "uce": "uc_carer_element_included_for_claimant", "lim": "uc_limited_capability_for_WRA",
    "cared": "is_cared_for_by_carer_benefit_recipient", "wfp": "winter_fuel_payment",
    "whp": "pension_age_winter_heating_payment", "cg": "adult_index_cg", "ccg": "childcare_grant",
    "c2l": "care_to_learn", "ma": "makes_marriage_allowance_election", "esa": "is_on_income_related_esa",
    "jsa": "is_on_income_based_jsa", "tax": "income_tax",
}
GROUP = {
    "uc": "universal_credit", "ucc": "uc_carer_element", "ucl": "uc_LCWRA_element", "ESA": "esa_income",
    "JSA": "jsa_income", "HB": "housing_benefit", "PC": "pension_credit", "ext": "extended_childcare_entitlement",
    "wal": "wales_childcare_offer", "net": "household_net_income", "ctr": "council_tax_reduction",
}
MODES = ["bare", "roles", "heads", "both"]
REFORM = {
    "gov.dwp.carers_allowance.rate": {"2013-01-01.2040-12-31": 100},
    "gov.dwp.universal_credit.elements.carer.amount": {"2013-01-01.2040-12-31": 300},
}


def draw(year, mode, rng, n):
    def pick(*x):
        return x[int(rng.integers(len(x)))]

    homes = []
    for h in range(n):
        units, people = [], {}
        two = rng.random() < 0.25
        for b in range(1 + two):
            kind = pick("carers", "carers", "legacy", "legacy", "old", "student", "teen")
            couple = rng.random() < 0.85
            ages = {"carers": (30, 35, 45, 60), "legacy": (30, 45, 60, 64), "old": (64, 67, 70, 73, 82),
                    "student": (20, 23, 30), "teen": (16, 18, 19)}[kind]
            first = pick(*ages)
            members = []
            for a in range(1 + couple):
                age = first if a == 0 or rng.random() < 0.6 else pick(*ages)
                p = {"age": age, "is_parent": True}
                pay = pick(0, 0, 0, 5000, 8000, 9000, 11000, 30000)
                p["employment_income_before_lsr"] = pay if kind != "old" else pick(0, 0, 5000)
                p["hours_worked"] = pick(0, 520, 900, 1500) if p["employment_income_before_lsr"] else 0
                p["self_employment_income"] = pick(0, 0, 0, 0, -500, 9000)
                p["capital_gains_before_response"] = pick(0, 0, 0, 5000, 5000, -100)
                if kind in ("carers", "old"):
                    p["care_hours"] = pick(0, 34, 35, 35, 35, 40)
                    p["would_claim_carers_allowance"] = bool(rng.random() < 0.7)
                    p["is_disabled_for_benefits"] = bool(rng.random() < 0.25)
                    p["is_severely_disabled_for_carers_allowance"] = bool(rng.random() < 0.2)
                    p["carers_allowance_reported"] = pick(0, 0, 0, 0, 4000)
                if kind == "old":
                    p["state_pension_reported"] = pick(0, 6000, 9000) if age >= 66 else 0
                    p["pension_credit_reported"] = pick(0, 0, 500)
                    p["private_pension_income"] = pick(0, 0, 8000)
                if kind == "legacy":
                    p["esa_income_reported"] = pick(0, 0, 1200, 4000)
                    p["jsa_income_reported"] = 0 if p["esa_income_reported"] else pick(0, 0, 3000)
                    p["esa_contrib_reported"] = pick(0, 0, 0, 2600)
                    p["is_disabled_for_benefits"] = bool(rng.random() < 0.5)
                if kind in ("student", "teen"):
                    p["current_education"] = "TERTIARY" if kind == "student" else "UPPER_SECONDARY"
                    p["childcare_grant_full_time_student"] = kind == "student"
                    if rng.random() < 0.3:
                        p["employment_income_before_lsr"] = 0
                name = f"{'ab'[b]}{a + 1}"
                people[name] = p
                members.append(name)
            for c in range(int(rng.integers(0, 3)) if kind != "old" else 0):
                name = f"{'ab'[b]}c{c}"
                people[name] = {"age": pick(1, 2, 3, 4, 8) if kind != "teen" else 1,
                                "dla_sc_category": pick("NONE", "HIGHER"),
                                "childcare_expenses": pick(0, 5000, 5000)}
                members.append(name)
            adults = [m for m in members if "c" not in m]
            head = pick(*adults)
            for m in members:
                if mode in ("roles", "both"):
                    people[m]["is_claimant_or_partner"] = m in adults
                if mode in ("heads", "both"):
                    people[m]["is_benunit_head"] = m == head
                    people[m]["is_household_head"] = b == 0 and m == head
            unit = {"would_claim_uc": bool(rng.random() < 0.5) if kind != "carers" else True,
                    "is_married": bool(couple and rng.random() < 0.7)}
            if mode == "both":
                unit["partners_care_for_same_severely_disabled_person"] = bool(rng.random() < 0.7)
            units.append((members, unit))
        home = {"region": pick(*REG), "rent": pick(0, 6000, 26000), "council_tax": 1500.0,
                "tenure_type": pick("RENT_PRIVATELY", "RENT_FROM_COUNCIL")}
        homes.append((people, units, home))
    return homes


def build(homes, year):
    P, B, H = {}, {}, {}
    dated = lambda d: {k: {year: v} for k, v in d.items()}
    for i, (people, units, home) in enumerate(homes):
        for o in (0, 1):
            names = list(people)[:: -1 if o else 1]
            for m in names:
                P[f"{i}.{o}.{m}"] = dated(people[m])
            for u, (members, unit) in enumerate(units[:: -1 if o else 1]):
                key = members[0][0]
                B[f"{i}.{o}.{key}"] = {"members": [f"{i}.{o}.{m}" for m in names if m in members], **dated(unit)}
            H[f"{i}.{o}"] = {"members": [f"{i}.{o}.{m}" for m in names], **dated(home)}
    return {"people": P, "benunits": B, "households": H}


@pytest.mark.parametrize("year", [2015, 2016, 2018, 2019, 2021, 2023, 2024, 2025, 2026, 2029])
def test_table(year):
    lines = []
    for m, mode in enumerate(MODES):
        homes = draw(year, mode, np.random.default_rng(year * 11 + m), 70)
        sim = Simulation(situation=build(homes, year), reform=REFORM if mode == "both" and year % 2 else None)
        out = {}
        for short, name in {**PERSON, **GROUP}.items():
            entity = sim.tax_benefit_system.variables[name].entity.key
            values = np.asarray(sim.calculate(name, year)).astype(float)
            for key, value in zip(sim.populations[entity].ids, values):
                if value != 0:
                    out.setdefault(str(key), {})[short] = round(float(value), 2)
        lines.append(f"ROWS {year} {mode} " + json.dumps(out, separators=(",", ":")).replace('"', ""))
    pytest.fail(f"table {year}\n" + "\n".join(lines), pytrace=False)
