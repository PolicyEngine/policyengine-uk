"""Throwaway check, not for merging: the review's household and its neighbours."""

import numpy as np

from policyengine_uk import Simulation

LEGACY = "is_responsible_for_child_or_young_person_for_legacy_benefits"
OUT = ["LHA_allowed_bedrooms", "LHA_category", "uc_housing_costs_element", "universal_credit"]


def run(cases, year, reform=None, out=OUT):
    people, units, homes = {}, {}, {}
    for name, (others, unit) in cases.items():
        ids = [name + "_r"]
        people[ids[0]] = {"age": {year: 30}, "is_household_head": {year: True}, "is_claimant_or_partner": {year: True}}
        for i, o in enumerate(others):
            ids.append(f"{name}_{i}")
            people[ids[-1]] = {
                "is_claimant_or_partner": {year: False},
                "current_education": {year: "NOT_IN_EDUCATION"},
                **{k: {year: v} for k, v in o.items()},
            }
        units[name] = {
            "members": ids, "would_claim_uc": {year: True}, "claims_all_entitled_benefits": {year: False},
            **{k: {year: v} for k, v in unit.items()},
        }
        homes[name] = {
            "members": ids, "rent": {year: 13_000}, "tenure_type": {year: "RENT_PRIVATELY"},
            "region": {year: "SOUTH_EAST"}, "brma": {year: "MAIDSTONE"},
        }
    s = Simulation(situation={"people": people, "benunits": units, "households": homes}, reform=reform)
    lines = []
    values = {v: np.asarray(s.calculate(v, year)) for v in out}
    for i, name in enumerate(cases):
        lines.append(f"{year} {name}: " + " ".join(str(values[v][i] if values[v].dtype.kind in "OSU" else round(float(values[v][i]), 2)) for v in out))
    return lines


P = "is_hospital_patient_for_over_52_weeks"
CB = "is_child_or_qualifying_young_person_for_child_benefit"
UC = "is_qualifying_young_person_for_universal_credit"


def t(age, away, cb=True, uc=False, **k):
    return {"age": age, CB: cb, UC: uc, P: away, **k}


def everyone(answer):
    unit = {} if answer is None else {LEGACY: answer}
    return {
        "alone": ([], unit),
        "eighteen_home": ([t(18, False)], unit),
        "eighteen_away": ([t(18, True)], unit),
        "two_one_away": ([t(18, True), t(19, False)], unit),
        "two_both_away": ([t(18, True), t(19, True)], unit),
        "sixteen_away_notqyp": ([t(16, True)], unit),
        "sixteen_home_and_18_away": ([t(16, False), t(18, True)], unit),
        "own_child_away": ([t(8, True)], unit),
        "own_qyp_away": ([t(17, True, uc=True)], unit),
        "child_home_18_away": ([t(8, False), t(18, True)], unit),
        "adult_away": ([t(40, True, cb=False)], unit),
        "adult_away_18_home": ([t(40, True, cb=False), t(18, False)], unit),
    }


def test_figures():
    lines = []
    lines += run({"report": ([], {LEGACY: True})}, 2026)
    for answer in (None, True, False):
        lines.append(f"-- answer {answer}")
        lines += run(everyone(answer), 2026)
    lines.append("-- years, supplied yes, nobody away / 18 away")
    for y in (2017, 2020, 2024, 2030):
        lines += run({"report": ([], {LEGACY: True}), "away": ([t(18, True)], {LEGACY: True})}, y)
    lines.append("-- reform: shared rate up to 25")
    reform = {"gov.dwp.LHA.shared_accommodation_age_threshold": {"2026-01-01.2026-12-31": 25}}
    lines += run({"away": ([t(18, True)], {LEGACY: True}), "none": ([], {LEGACY: False})}, 2026, reform)
    raise AssertionError("\n".join(["FIGURES"] + ["E   " + x for x in lines]))


def test_worked_household():
    year, lines = 2026, []
    for away in (False, True):
        s = Simulation(situation={
            "people": {
                "parent": {"age": {year: 70}, "is_household_head": {year: True}},
                "son": {"age": {year: 40}, "weekly_hours": {year: 0}, "current_education": {year: "NOT_IN_EDUCATION"},
                        "esa_contrib": {year: 5_000}, "savings": {year: 0}, P: {year: away}} if False else
                       {"age": {year: 40}, "weekly_hours": {year: 0}, "current_education": {year: "NOT_IN_EDUCATION"}, P: {year: away}},
            },
            "benunits": {
                "a": {"members": ["parent"], "claims_all_entitled_benefits": {year: True}},
                "b": {"members": ["son"], "would_claim_uc": {year: False}, "claims_all_entitled_benefits": {year: False}},
            },
            "households": {"h": {"members": ["parent", "son"], "rent": {year: 9_880}, "tenure_type": {year: "RENT_PRIVATELY"},
                                 "region": {year: "SOUTH_EAST"}, "brma": {year: "MAIDSTONE"}, "council_tax": {year: 2_000}}},
        })
        for v in ("pension_credit", "housing_benefit", "housing_benefit_non_dep_deductions", "council_tax_reduction_non_dep_deductions", "council_tax_reduction"):
            x = np.asarray(s.calculate(v, year))
            lines.append(f"away={away} {v} {x} weekly {np.round(x / 52, 2)}")
    raise AssertionError("\n".join(["WORKED"] + ["E   " + x for x in lines]))
