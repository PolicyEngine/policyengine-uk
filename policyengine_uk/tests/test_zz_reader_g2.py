"""Throwaway: prints tables for a review. Not for merging."""
import hashlib
import numpy as np
import pytest
from policyengine_uk import CountryTaxBenefitSystem, Simulation

INPUT = "is_barred_from_carer_support_payment_by_education"
SAME = "partners_care_for_same_severely_disabled_person"
HAS = INPUT in CountryTaxBenefitSystem().variables
PV = ["carers_allowance", "carer_support_payment_pre_couple_limit", "carer_support_payment_pre_overlap", "carer_support_payment", "scottish_carer_supplement",
      "is_entitled_to_carer_benefit", "uc_has_regular_and_substantial_caring_responsibilities", "uc_carer_element_included_for_claimant"]
BV = [SAME, "uc_carer_element", "universal_credit", "pension_credit", "carer_premium", "housing_benefit", "council_tax_reduction",
      "council_tax_reduction_carer_premium", "carer_minimum_guarantee_addition"]
HV = ["household_net_income"]


def build(homes, year, reform=None, bar=True):
    people, bus, hhs = {}, {}, {}
    for i, h in enumerate(homes):
        members = []
        for b, unit in enumerate(h["units"]):
            names = []
            for j, p in enumerate(unit["people"]):
                q = dict(p)
                b_ = q.pop("bar", None)
                if HAS and bar and b_ is not None:
                    q[INPUT] = b_
                n = f"p{i}_{b}_{j}"
                people[n] = {k: {year: v} for k, v in q.items()}
                names.append(n)
            bus[f"b{i}_{b}"] = {"members": names, **{k: {year: v} for k, v in unit.get("bu", {}).items()}}
            members += names
        hhs[f"h{i}"] = {"members": members, **{k: {year: v} for k, v in h["hh"].items()}}
    return Simulation(situation={"people": people, "benunits": bus, "households": hhs}, reform=reform)


def draw(seed, n):
    r = np.random.default_rng(seed)
    c = lambda *v: v[r.integers(len(v))]
    homes = []
    for _ in range(n):
        units = []
        for u in range(c(1, 1, 2)):
            ppl = []
            for a in [c(15, 16, 17, 18, 19, 20, 40, 66, 70)] + ([c(16, 18, 19, 19, 20, 25, 45, 70)] if r.random() < 0.7 else []):
                ppl.append({
                    "age": a, "care_hours": c(0, 34.99, 35, 35, 40), "carers_allowance_reported": c(0, 0, 4000),
                    "employment_income": c(0, 0, 0, -100, 0.01, 10608, 10608.52, 30000), "self_employment_income": c(0, 0, 0, -500, 3000),
                    "would_claim_carers_allowance": c(True, True, True, False), "cares_for_severely_disabled_person": c(True, True, True, False),
                    "is_in_full_time_education_for_carers_allowance": c(False, False, True), "uc_limited_capability_for_WRA": c(False, False, True),
                    "esa_contrib_reported": c(0, 0, 0, 3000, 4500), "is_claimant_or_partner": True, "bar": c(True, True, False)})
            if r.random() < 0.25:
                ppl.append({"age": c(0, 5, 12)})
            bu = {}
            if len([p for p in ppl if "bar" in p]) == 2 and r.random() < 0.5:
                bu[SAME] = c(True, True, False)
            units.append({"people": ppl, "bu": bu})
        homes.append({"units": units, "hh": {"region": c("SCOTLAND", "SCOTLAND", "SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND"),
                                             "council_tax": c(0, 1500), "rent": c(0, 6000)}})
    return homes


R = "gov.social_security_scotland.carer_support_payment."



def elect(ppl, cand):
    """One award for a couple: larger, then reported, then head (elder), then elder, then first."""
    top = max(cand)
    ok = [i for i in range(2) if cand[i] > 0 and cand[i] >= top]
    if not ok:
        return None
    ok = [i for i in ok if ppl[i]["carers_allowance_reported"] > 0] or ok
    return ok


def draw2(seed, n):
    r = np.random.default_rng(seed)
    c = lambda *v: v[r.integers(len(v))]
    homes = []
    for _ in range(n):
        y = {"age": c(16, 17, 18, 19, 19), "bar": True, "carers_allowance_reported": c(4000, 4000, 0)}
        e = {"age": c(17, 19, 20, 25, 40, 64, 70), "bar": c(False, False, True), "carers_allowance_reported": c(0, 0, 0, 4000)}
        for p in (y, e):
            p.update({"care_hours": c(35, 35, 35, 40, 34.99), "employment_income": c(0, 0, 0, 5000, 10608, 10608.52), "self_employment_income": c(0, 0, 0, -500),
                      "is_in_full_time_education_for_carers_allowance": c(False, False, True), "uc_limited_capability_for_WRA": c(False, False, True),
                      "esa_contrib_reported": c(0, 0, 0, 3000, 4500), "is_claimant_or_partner": True})
        ppl = [y, e] if r.random() < 0.5 else [e, y]
        if r.random() < 0.3:
            ppl.append({"age": 5})
        homes.append({"units": [{"people": ppl, "bu": {SAME: c(True, True, True, False)}}], "hh": {"region": "SCOTLAND", "council_tax": 1500, "rent": c(0, 6000)}})
    return homes


SHOW = PV + BV + ["is_uc_eligible", "uc_LCWRA_element", "esa_contrib", "child_benefit", "income_tax", "benefit_cap_reduction"]



WIDE = ["carers_allowance", "carer_support_payment_pre_overlap", "carer_support_payment", "scottish_carer_supplement", "uc_carer_element_included_for_claimant", "is_uc_assessed_claimant",
        "uc_carer_element", "uc_LCWRA_element", "uc_standard_allowance", "uc_income_reduction", "uc_unearned_income", "universal_credit_pre_benefit_cap", "benefit_cap_reduction", "universal_credit", "pension_credit",
        "housing_benefit", "council_tax_reduction", "carer_premium", "council_tax_reduction_carer_premium", "esa_contrib", "income_support", "income_tax", "child_benefit", "scottish_child_payment", "household_benefits", "household_tax", "household_net_income"]


def show(sim, homes, year, h):
    d = {}
    for n in WIDE:
        if n not in sim.tax_benefit_system.variables:
            continue
        ent = sim.tax_benefit_system.variables[n].entity.key
        sizes = [1 if ent == "household" else sum(len(u["people"]) if ent == "person" else 1 for u in x["units"]) for x in homes]
        o = sum(sizes[:h])
        d[n] = [round(float(q), 2) for q in np.asarray(sim.calculate(n, year), dtype=float)[o:o + sizes[h]]]
    return d


def off(homes):
    return [{**h, "units": [{**u, "people": [{**p, "bar": False} if "bar" in p else p for p in u["people"]]} for u in h["units"]]} for h in homes]


def test_detail():
    out = []
    for fn, year, h in ((lambda y: draw2(9000 + y, 500), 2029, 52), (lambda y: draw2(9000 + y, 500), 2029, 246), (lambda y: draw2(9000 + y, 500), 2026, 171), (lambda y: draw(7000 + y, 700), 2029, 335)):
        homes = fn(year)
        a, b = show(build(off(homes), year), homes, year, h), show(build(homes, year), homes, year, h)
        out.append(f"== {year} h{h} " + str([p.get("self_employment_income") for u in homes[h]["units"] for p in u["people"]]))
        out += [f"  {n} {a[n]} > {b[n]}" for n in a if a[n] != b[n]]
        out += [f"  same {n} {a[n]}" for n in ("universal_credit", "is_uc_assessed_claimant", "esa_contrib", "uc_LCWRA_element") if a[n] == b[n]]
    pytest.fail("\n".join(out), pytrace=False)


def test_examples():
    out = []
    S = {"region": "SCOTLAND"}
    young = {"age": 19, "care_hours": 35, "is_claimant_or_partner": True, "bar": True}
    eld = {"age": 25, "care_hours": 35, "is_claimant_or_partner": True}
    ex = [
        ("worked household", {"units": [{"people": [{"age": 45, "employment_income": 60000}, {"age": 44}, {"age": 17, "care_hours": 35, "bar": True, "is_in_full_time_education_for_carers_allowance": True}], "bu": {}}], "hh": S}),
        ("paid but over earnings limit", {"units": [{"people": [{**young, "employment_income": 20000, "carer_support_payment": 4495.40}, eld], "bu": {SAME: True}}], "hh": S}),
        ("paid but barred", {"units": [{"people": [{**young, "carer_support_payment": 4495.40}, eld], "bu": {SAME: True}}], "hh": S}),
        ("both barred", {"units": [{"people": [young, {**young, "age": 18}], "bu": {SAME: True}}], "hh": S}),
        ("elder on 21 hours course, young LCWRA", {"units": [{"people": [{**young, "carers_allowance_reported": 4000, "uc_limited_capability_for_WRA": True}, {**eld, "is_in_full_time_education_for_carers_allowance": True}], "bu": {SAME: True}}], "hh": S}),
        ("no transfer: elder reported, elder LCWRA", {"units": [{"people": [young, {**eld, "carers_allowance_reported": 4000, "uc_limited_capability_for_WRA": True}], "bu": {SAME: True}}], "hh": S}),
    ]
    homes = [e[1] for e in ex]
    a, b = build(off(homes), 2026), build(homes, 2026)
    for i, (nm, _) in enumerate(ex):
        x, y = show(a, homes, 2026, i), show(b, homes, 2026, i)
        out.append("== " + nm)
        out += [f"  {n} {x[n]} > {y[n]}" for n in ("carer_support_payment_pre_overlap", "carer_support_payment", "scottish_carer_supplement", "uc_carer_element_included_for_claimant", "uc_carer_element", "universal_credit", "household_net_income")]
    pytest.fail("\n".join(out), pytrace=False)
