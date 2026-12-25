"""Made-up homes, one for each clause of SI 2002/1792 Schedule II. 2025-26 unless said."""

import pytest
from policyengine_uk import Simulation

W = 52
LOW = 19.65
B = {183: 45.15, 266: 62.00, 348: 101.35, 463: 115.45, 577: 126.65}
X = "pension_credit_non_dependant_exception"
REL = {"householder_relationship": "CLOSE_RELATIVE"}
OUT = {"current_education": "NOT_IN_EDUCATION"}
PUPIL = {"current_education": "UPPER_SECONDARY", "is_in_full_time_education": True}


def owner(cost=95, extra=None, unit=None, **p):
    return (
        {"o": {"age": 78, "state_pension": 160 * W, "is_household_head": True, **p}, **(extra or {})},
        {"claims_all_entitled_benefits": True, "pension_credit_eligible_housing_costs": cost * W, **(unit or {})},
    )


def pair(cost=95, h=None, w=None, extra=None):
    return (
        {
            "o": {"age": 78, "state_pension": 110 * W, "is_household_head": True, **(h or {})},
            "ow": {"age": 75, "state_pension": 110 * W, **(w or {})},
            **(extra or {}),
        },
        {"claims_all_entitled_benefits": True, "pension_credit_eligible_housing_costs": cost * W},
    )


def sis(cost, extra=None, unit=None, name="s", **p):
    return (
        {name: {"age": 71, "state_pension": 170 * W, **p}, **(extra or {})},
        {"claims_all_entitled_benefits": True, "pension_credit_eligible_housing_costs": cost * W, **(unit or {})},
    )


def fam(unit=None, claim=False, **people):
    return people, {"claims_all_entitled_benefits": claim, **(unit or {})}


def job(pay, hours=37, age=41, **p):
    return {"age": age, "weekly_hours": hours, "employment_income": pay * W, **p}


IDLE = {"age": 41}
C = {}


def case(name, units, *d, year=2025, award=None, **home):
    assert name not in C
    C[name] = (units, d, year, award, home)



Y24 = {"age": 24, **OUT}
case("24 idle, would_claim_uc false", [owner(), fam(unit={"would_claim_uc": False}, a=Y24)], LOW)
case("24 idle, no claim entry at all", [owner(), ({"a": Y24}, {})], 0)
case("24 idle, would_claim_uc false, 2026", [owner(), fam(unit={"would_claim_uc": False}, a=Y24)], 20.40, year=2026)
case("22 idle student-free, would_claim_uc false and 30 partner", [owner(), fam(unit={"would_claim_uc": False}, a={"age": 23, **OUT}, b={"age": 22, **OUT})], LOW)
case("2016 esa support, would_claim_uc false", [owner(150), fam(unit={"would_claim_uc": False}, a={**Y24, "esa_income_reported": 60 * W, "esa_includes_support_component": True})], 14.65, year=2016)
case("2016 esa support, would_claim_uc unset", [owner(150), fam(a={**Y24, "esa_income_reported": 60 * W, "esa_includes_support_component": True})], 14.65, year=2016)
case("2015 esa support, would_claim_uc unset", [owner(150), fam(a={**Y24, "esa_income_reported": 60 * W, "esa_includes_support_component": True})], 14.55, year=2015)
case("couple 205.63 + 60.37 = 266", [owner(150), fam(a=job(205.63), b=job(60.37, hours=8))], 62.00)
case("couple 205.64 + 60.37", [owner(150), fam(a=job(205.64), b=job(60.37, hours=8))], 62.00)
case("couple 205.62 + 60.37", [owner(150), fam(a=job(205.62), b=job(60.37, hours=8))], 45.15)
for pay, other in ((301.15, 46.85), (283.07, 64.93), (266.1, 81.9), (266.7, 81.3), (252.35, 95.65)):
    case(f"one person {pay} + carer's allowance {other} = 348", [owner(150), fam(a=job(pay, carers_allowance=other * W))], 101.35)
    case(f"one person {pay} + pension {other} = 348", [owner(150), fam(a=job(pay, private_pension_income=other * W))], 101.35)
for pay in (50.5, 60.37, 71.23, 99.99, 100.01, 120.6):
    case(f"couple {pay} to 348", [owner(150), fam(a=job(348 - pay), b=job(pay, hours=8))], 101.35)
    case(f"couple {pay} to 577", [owner(150), fam(a=job(577 - pay), b=job(pay, hours=8))], 126.65)
HA = dict(rent=200 * W, tenure_type="RENT_FROM_HA")
case("HB beside: couple 205.63 + 60.37", [owner(150), fam(a=job(205.63), b=job(60.37, hours=8))], 0, **HA)
case("HB beside: relative with personal_rent", [owner(150), fam(a={**IDLE, **REL, "personal_rent": 50 * W})], LOW, **HA)
case("HB beside: 24 idle would_claim_uc false", [owner(150), fam(unit={"would_claim_uc": False}, a=Y24)], 0, **HA)
case("relative personal_rent at work", [owner(150), fam(a=job(700, **REL, personal_rent=50 * W))], 126.65)
case("son board 50 own bill none, PARENT", [owner(150), fam(a=job(700, householder_relationship="PARENT", personal_rent=50 * W))], 126.65)
case("son boarder unpaid balance, no relationship", [owner(150), fam(a=job(700, rent_paid_as_boarder=50 * W))], 0)
case("son NONCOMMERCIAL rent", [owner(150), fam(a=job(700, personal_rent=50 * W, householder_rent_agreement_type="NON_COMMERCIAL"))], 126.65)
case("son NONCOMMERCIAL boarder", [owner(150), fam(a=job(700, rent_paid_as_boarder=50 * W, householder_rent_agreement_type="NON_COMMERCIAL"))], 126.65)


def build(units, year, home):
    people, benunits = {}, {}
    for i, (members, unit) in enumerate(units):
        for n, v in members.items():
            people[f"{n}{i}"] = {k: {year: x} for k, x in v.items()}
        benunits[f"u{i}"] = {"members": [f"{n}{i}" for n in members], **{k: {year: x} for k, x in unit.items()}}
    return Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {"h": {"members": list(people), **{k: {year: v} for k, v in {"tenure_type": "OWNED_OUTRIGHT", "country": "ENGLAND", **home}.items()}}},
        }
    )


def check(name):
    units, want, year, award, home = C[name]
    try:
        sim = build(units, year, home)
        cost = sim.calculate("pension_credit_eligible_housing_costs", year).astype(float)
        add = sim.calculate("housing_costs_minimum_guarantee_addition", year).astype(float)
        pc = sim.calculate("pension_credit", year).astype(float) / W
    except Exception as error:
        return f"{name}: {type(error).__name__} {str(error)[:150]}"
    got = [round(float(x), 2) for x in ((cost - add) / W)[cost > 0]]
    ok = all(abs(g - w) < 0.006 for g, w in zip(got, want, strict=True))
    if home.get("rent"):
        return f"{name}: got {got} HB deductions {(sim.calculate('housing_benefit_non_dep_deductions', year) / W).round(2).tolist()} HB {(sim.calculate('housing_benefit', year) / W).round(2).tolist()}"
    if not ok or (award is not None and abs(pc[0] - award) > 0.006):
        return f"{name}: want {want} got {got} award {award} {pc.round(2).tolist()}"


@pytest.mark.parametrize("part", range(4))
def test_reader(part):
    names = list(C)[part::4]
    wrong = [r for r in map(check, names) if r]
    pytest.fail(f"{len(names)} homes, {len(wrong)} differ\n" + "\n".join(wrong), pytrace=False)
