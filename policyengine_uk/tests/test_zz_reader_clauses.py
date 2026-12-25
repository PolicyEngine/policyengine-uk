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



SHARE = {"liable_for_share_of_household_rent": True}
Y24 = {"age": 24, **OUT}
P19 = {"age": 19, **PUPIL}
case("mother and pupil 19", [owner(), fam(a=IDLE, c=P19)], 2 * LOW)
case("pupil 18 in a unit of his own", [owner(), fam(a={"age": 18, **PUPIL})], 0)
case("older brother is head by age", [({"o": {"age": 78, "state_pension": 160 * W}}, owner()[1]), fam(a={"age": 84, "state_pension": 290 * W})], LOW)
case("grown son in own family, son is head", [({"o": {"age": 78, "state_pension": 160 * W}, "c": job(500, age=40, is_household_head=True)}, owner(150)[1])], 115.45)
case("son is head of the home, lodger pays", [({"o": {"age": 78, "state_pension": 160 * W}}, owner(150)[1]), fam(a=job(300, is_household_head=True))], 62.00)
case("24 on maternity allowance and uc", [owner(150), fam(a=job(300, age=24, universal_credit_reported=20 * W))], 101.35 if 320 >= 348 else 62.00)
case("24 on maternity pay, uc reported", [owner(150), fam(a={**Y24, "weekly_hours": 37, "statutory_maternity_pay": 187 * W, "universal_credit_reported": 20 * W})], LOW)
case("24 on maternity allowance, uc reported", [owner(150), fam(a={**Y24, "weekly_hours": 37, "maternity_allowance": 187 * W, "universal_credit_reported": 20 * W})], 0)
case("own 24 on uc with wages", [owner(150, extra={"c": job(50, hours=6, age=24, universal_credit_reported=50 * W, **OUT)})], LOW)
case("aa by category", [owner(150, aa_category="LOWER"), fam(a=IDLE)], 0)
case("pip by category", [owner(150, pip_dl_category="STANDARD"), fam(a=IDLE)], 0)
case("pip mobility by category", [owner(150, pip_m_category="STANDARD"), fam(a=IDLE)], LOW)
case("pays flag, relative, personal_rent", [owner(150), fam(a=job(700, pays_rent_to_householder=True, **REL, personal_rent=50 * W))], 126.65)
case("pays flag for the wife only, son", [owner(150), fam(a={"age": 58}, b={"age": 57, "pays_rent_to_householder": True}, c={"age": 28})], 0)
case("relative, benunit_rent, at work", [owner(150), fam(unit={"benunit_rent": 50 * W}, a=job(700, **REL))], 126.65)
case("relative, personal_rent, freehold", [owner(150), fam(a=job(700, **REL, personal_rent=50 * W))], 126.65, tenure_type="OWNED_WITH_MORTGAGE")
case("relative boarder with arrears", [owner(150), fam(unit={"benunit_rent": 60 * W}, a=job(700, **REL, rent_paid_as_boarder=50 * W))], 126.65)
case("yearly pounds: 10692.76 + 3139.24 = 266 x 52", [owner(150), fam(a={"age": 41, "weekly_hours": 37, "employment_income": 10692.76}, b={"age": 41, "employment_income": 3139.24})], 62.00)
case("yearly pounds: 10693 + 3139 = 266 x 52", [owner(150), fam(a={"age": 41, "weekly_hours": 37, "employment_income": 10693.0}, b={"age": 41, "employment_income": 3139.0})], 62.00)
for y in (2017, 2018, 2019):
    case(f"{y} esa support entered", [owner(150), fam(unit={"would_claim_uc": False}, a={**Y24, "esa_income_reported": 60 * W, "esa_includes_support_component": True})], {2017: 14.8, 2018: 15.25, 2019: 15.6}[y], year=y)
HA = dict(rent=200 * W, tenure_type="RENT_FROM_HA")
case("HB on main: relative with personal_rent", [owner(150, personal_rent=200 * W), fam(a={**IDLE, **REL, "personal_rent": 50 * W})], 0, **HA)
case("HB on main: relative with boarder rent", [owner(150, personal_rent=200 * W), fam(a={**IDLE, **REL, "personal_rent": 50 * W, "rent_paid_as_boarder": 50 * W})], 0, **HA)
case("two sisters renting, HB, friend", [owner(75, personal_rent=100 * W), sis(75, unit=SHARE, personal_rent=100 * W), fam(a=IDLE)], 0, 0, **HA)
FAMILY = [fam(claim=True, a=job(180, hours=20), k={"age": 6}, k2={"age": 4}), fam(claim=True, a=job(260), b={"age": 40}, k={"age": 8}), fam(claim=True, a=job(120, hours=17, age=33), k={"age": 1}), fam(claim=True, a=job(400), b=job(90, hours=9), k={"age": 15})]
for y in (2015, 2017, 2019, 2021, 2023, 2024, 2025, 2026):
    for i, f in enumerate(FAMILY):
        case(f"same income as HB {i} {y}", [owner(150), f], -1, year=y)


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
