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
P19 = {"age": 19, **PUPIL}
START = "age_started_or_accepted_current_education_or_training"
case("mother and pupil 19 started 17", [owner(), fam(a=IDLE, c={**P19, START: 17})], 2 * LOW)
case("mother and pupil 19 started 19", [owner(), fam(a=IDLE, c={**P19, START: 19})], LOW)
S = {**Y24, "esa_income_reported": 130 * W, "esa_includes_support_component": True}
N = {**Y24, "esa_income_reported": 90 * W, "esa_includes_support_component": False}
for y, d in ((2017, 14.8), (2018, 15.25), (2020, 15.85), (2022, 16.45), (2024, 19.3), (2025, 19.65)):
    case(f"{y} support component entered", [owner(150), fam(unit={"would_claim_uc": False}, a=S)], d, year=y)
    case(f"{y} no component entered", [owner(150), fam(unit={"would_claim_uc": False}, a=N)], 0, year=y)
case("DLA friend 24 support unset", [owner(150), fam(unit={"would_claim_uc": False}, a={**Y24, "esa_income_reported": 90 * W})], 0)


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
    if name.startswith("same income"):
        hb = float(sim.calculate("household_benefits_individual_non_dep_deduction", year)[1]) / W
        want = (hb,)
        ok = abs(hb - got[0]) < 0.006
    if home.get("rent"):
        return f"{name}: got {got} HB deductions {(sim.calculate('housing_benefit_non_dep_deductions', year) / W).round(2).tolist()} HB {(sim.calculate('housing_benefit', year) / W).round(2).tolist()}"
    if not ok or (award is not None and abs(pc[0] - award) > 0.006):
        return f"{name}: want {want} got {got} award {award} {pc.round(2).tolist()}"


@pytest.mark.parametrize("part", range(4))
def test_reader(part):
    names = list(C)[part::4]
    wrong = [r for r in map(check, names) if r]
    pytest.fail(f"{len(names)} homes, {len(wrong)} differ\n" + "\n".join(wrong), pytrace=False)
