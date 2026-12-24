"""Throwaway check, not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation

P = "is_hospital_patient_for_over_52_weeks"
Y = 2026


def sim(people, units, home, year=Y, **kw):
    def t(d):
        return {k: (v if k == "members" else {year: v}) for k, v in d.items()}

    return Simulation(
        situation={
            "people": {k: t(v) for k, v in people.items()},
            "benunits": {k: t(v) for k, v in units.items()},
            "households": {"h": {"members": list(people), **t(home)}},
        },
        **kw,
    )


def show(s, names, year=Y):
    out = []
    for n in names.split():
        a = s.calculate(n, year)
        a = np.asarray(getattr(a, "values", a))
        out.append(
            f"{n}={[str(x) if a.dtype.kind in 'OSU' else round(float(x), 2) for x in a]}"
        )
    return "; ".join(out)


NONE = dict(
    would_claim_uc=False,
    income_support=0,
    jsa_income=0,
    esa_income=0,
    pension_credit=0,
)
OWN = dict(tenure_type="OWNED_OUTRIGHT", council_tax=2_000, savings=0)
PLACES = {
    "Scotland": dict(country="SCOTLAND", region="SCOTLAND", local_authority="GLASGOW_CITY"),
    "England": dict(country="ENGLAND", region="SOUTH_EAST", local_authority="MAIDSTONE"),
    "Wales": dict(country="WALES", region="WALES", local_authority="CARDIFF"),
}
RENT = dict(tenure_type="RENT_PRIVATELY", region="SOUTH_EAST", brma="MAIDSTONE")
C = dict(is_claimant_or_partner=True)
N = dict(is_claimant_or_partner=False, current_education="NOT_IN_EDUCATION")
NOQ = dict(
    is_child_or_qualifying_young_person_for_child_benefit=False,
    is_qualifying_young_person_for_universal_credit=False,
)


def lines():
    for place, area in PLACES.items():
        for flag in (True, False):
            s = sim(
                {
                    "dad": dict(age=70, state_pension=13_000, is_household_head=True, **N),
                    "son": dict(age=40, weekly_hours=0, is_household_head=False, **{P: flag}, **C),
                },
                {"u": dict(members=["dad", "son"], universal_credit_pre_benefit_cap=0, **NONE)},
                {**OWN, **area},
            )
            yield f"P1 {place} patient={flag}: " + show(
                s, "council_tax_reduction_non_dep_deductions council_tax_reduction"
            )
    uc = (
        "LHA_allowed_bedrooms LHA_category uc_housing_costs_element universal_credit "
        "housing_benefit_LHA_allowed_bedrooms housing_benefit_LHA_category "
        "housing_benefit_has_non_dependant"
    )
    claim = dict(would_claim_uc=True, claims_all_entitled_benefits=False)
    for age, q in ((16, NOQ), (17, NOQ), (18, {**NOQ, "is_child_or_qualifying_young_person_for_child_benefit": True})):
        for flag in (True, False):
            s = sim(
                {
                    "renter": dict(age=30, is_household_head=True, **C),
                    "teen": dict(age=age, **N, **q, **{P: flag}),
                },
                {"u": dict(members=["renter", "teen"], **claim)},
                dict(rent=13_000, **RENT),
            )
            yield f"P2 teen {age} patient={flag}: " + show(s, uc)
    for label, q in (("UC young person", dict(is_child_or_qualifying_young_person_for_child_benefit=True, is_qualifying_young_person_for_universal_credit=True)), ("left school, nothing entered", {}), ("child of 8", dict(age=8))):
        for age in (16, 17, 18):
            s = sim(
                {"renter": dict(age=30, is_household_head=True, **C), "teen": {**dict(age=age, **N, **{P: True}), **q}},
                {"u": dict(members=["renter", "teen"], **claim)},
                dict(rent=13_000, **RENT),
            )
            yield f"P2 {label} {age} patient: " + show(s, "LHA_allowed_bedrooms LHA_category housing_benefit_LHA_allowed_bedrooms housing_benefit_LHA_category is_qualifying_young_person_for_universal_credit")
    s = sim(
        {"renter": dict(age=30, is_household_head=True, **C)},
        {"u": dict(members=["renter"], **claim)},
        dict(rent=13_000, **RENT),
    )
    yield "P2 renter alone: " + show(s, uc)
    for flag in (True, False):
        s = sim(
            {
                "renter": dict(age=62, is_household_head=True, **C),
                "friend": dict(age=40, **C),
                "foster": dict(age=17, is_looked_after_by_local_authority=True, **N, **NOQ, **{P: flag}),
            },
            {
                "u": dict(members=["renter"], **claim),
                "v": dict(members=["friend", "foster"], liable_for_share_of_household_rent=True, would_claim_uc=False),
            },
            dict(rent=13_000, **RENT),
        )
        yield f"P2 joint foster patient={flag}: " + show(s, "uc_non_dependants_counted LHA_allowed_bedrooms")
    for others in (1, 3):
        for flag in (True, False):
            people = {"renter": dict(age=30, employment_income=18_000, is_household_head=True, **C)}
            units = {"u": dict(members=["renter"], **claim)}
            for i in range(others):
                people[f"o{i}"] = dict(age=40, **C, **{P: flag and i == 0})
                units[f"v{i}"] = dict(members=[f"o{i}"], would_claim_uc=False)
            s = sim(
                people,
                units,
                dict(rent=24_000, tenure_type="RENT_PRIVATELY", region="NORTH_WEST", brma="EAST_CHESHIRE"),
            )
            yield f"P3 Cheshire others={others} patient={flag}: " + show(s, "LHA_category universal_credit uc_non_dep_deductions")
    # BODY.md's household, with nothing entered for the benefits themselves.
    for flag in (True, False):
        s = sim(
            {
                "dad": dict(age=70, is_household_head=True, **C),
                "son": dict(age=40, weekly_hours=0, esa_contrib_reported=5_000, current_education="NOT_IN_EDUCATION", **C, **{P: flag}),
            },
            {
                "u": dict(members=["dad"], claims_all_entitled_benefits=True, would_claim_pc=True, would_claim_housing_benefit=True),
                "v": dict(members=["son"], would_claim_uc=False),
            },
            dict(rent=9_880, council_tax=2_000, savings=0, local_authority="MAIDSTONE", country="ENGLAND", **RENT),
        )
        yield f"BODY patient={flag}: " + show(
            s,
            "guarantee_credit housing_benefit_non_dep_deductions housing_benefit "
            "council_tax_reduction_non_dep_deductions council_tax_reduction esa_contrib",
        )
    # Oxford: more Universal Credit can mean less Council Tax Reduction.
    for flag in (True, False):
        s = sim(
            {
                "renter": dict(age=40, employment_income=24_000, is_household_head=True, **C),
                "son": dict(age=30, weekly_hours=0, **C, **{P: flag}),
            },
            {"u": dict(members=["renter"], would_claim_uc=True, claims_all_entitled_benefits=True), "v": dict(members=["son"], would_claim_uc=False)},
            dict(rent=10_800, council_tax=2_000, savings=0, country="ENGLAND", region="SOUTH_EAST", local_authority="OXFORD", tenure_type="RENT_PRIVATELY"),
        )
        yield f"Oxford patient={flag}: " + show(s, "universal_credit council_tax_reduction oxford_council_tax_reduction_non_dep_deductions")
    # newissue.md part 3, and the patient's own partner and child in the claim.
    for who in ("child", "son", None):
        s = sim(
            {
                "renter": dict(age=62, is_household_head=True, **C),
                "son": dict(age=40, weekly_hours=0, **C, **{P: who == "son"}),
                "child": dict(age=2, is_claimant_or_partner=False, **{P: who == "child"}),
            },
            {"u": dict(members=["renter"], **claim), "v": dict(members=["son", "child"], would_claim_uc=False)},
            dict(rent=13_000, **RENT),
        )
        yield f"under 5, patient={who}: " + show(s, "LHA_allowed_bedrooms housing_benefit_LHA_allowed_bedrooms uc_non_dep_deductions housing_benefit_non_dep_deductions")
    # A reform, and an entry for another year only.
    reform = {"gov.dwp.universal_credit.elements.housing.non_dep_deduction.amount": {"2026-01-01.2030-12-31": 200}}
    for flag in (True, False):
        s = sim(
            {"renter": dict(age=62, is_household_head=True, **C), "son": dict(age=40, **C, **{P: flag})},
            {"u": dict(members=["renter"], **claim), "v": dict(members=["son"], would_claim_uc=False)},
            dict(rent=6_000, **RENT),
            reform=reform,
        )
        yield f"reform patient={flag}: " + show(s, "uc_non_dep_deductions universal_credit")
    s = Simulation(
        situation={
            "people": {"r": {"age": {2026: 70}, "is_household_head": {2026: True}}, "s": {"age": {2026: 40}, P: {2025: True}}},
            "benunits": {"u": {"members": ["r"]}, "v": {"members": ["s"], "would_claim_uc": {2026: False}}},
            "households": {"h": {"members": ["r", "s"], "rent": {2026: 6_000}, "tenure_type": {2026: "RENT_PRIVATELY"}, "region": {2026: "SOUTH_EAST"}, "brma": {2026: "MAIDSTONE"}}},
        }
    )
    yield "entered for 2025 only: " + show(s, f"{P} housing_benefit_non_dep_deductions")
    yield "entered for 2025 only, 2028: " + show(s, f"{P}", 2028)
    base = {"r": {"age": {2026: 70}, "is_household_head": {2026: True}}, "s": {"age": {2026: 40}, P: {2025: True, 2026: False}}}
    s = Simulation(situation={"people": base, "benunits": {"u": {"members": ["r"]}, "v": {"members": ["s"]}}, "households": {"h": {"members": ["r", "s"]}}})
    yield "2025 true, 2026 false: " + show(s, P) + show(s, P, 2027) + show(s, P, 2025) + show(s, P, 2024)
    for year in range(2015, 2031):
        s = sim(
            {
                "dad": dict(age=70, state_pension=5_000, is_household_head=True, **C),
                "son": dict(age=40, weekly_hours=0, current_education="NOT_IN_EDUCATION", **C, **{P: True}),
                "wife": dict(age=40, weekly_hours=0, current_education="NOT_IN_EDUCATION", **C),
            },
            {"u": dict(members=["dad"]), "v": dict(members=["son", "wife"], is_couple=True, **NONE)},
            dict(rent=9_000, council_tax=2_000, **PLACES["Scotland"], tenure_type="RENT_PRIVATELY"),
            year=year,
        )
        yield f"{year}: " + show(
            s,
            "housing_benefit_LHA_allowed_bedrooms housing_benefit_non_dep_deductions "
            "council_tax_reduction_non_dep_deductions uc_non_dep_deductions",
            year,
        )


def test_figures():
    out = []
    gen = lines()
    while True:
        try:
            out.append(next(gen))
        except StopIteration:
            break
        except Exception as e:  # the generator ends at the first error
            out.append(f"ERROR {type(e).__name__}: {str(e)[:300]}")
            break
    raise AssertionError("FIGURES\n" + "\n".join(out))
