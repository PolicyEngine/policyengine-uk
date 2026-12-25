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


# 1(5)
case("partner", [pair()], 0, award=221.60)
case("partner + idle friend", [pair(), fam(a=IDLE)], LOW, award=201.95)
case("second wife", [owner(), fam(a={"age": 70, X: "ADDITIONAL_SPOUSE"})], 0, award=162.10)
case("no second wife", [owner(), fam(a={"age": 70, "state_pension": 290 * W})], LOW, award=142.45)
case("own 19 out of school at work", [owner(extra={"c": job(500, age=19, **OUT)})], 0)
case("own 20 at work", [owner(cost=150, extra={"c": job(500, age=20, **OUT)})], 115.45)
case("own 19 beside joint owner sister", [owner(extra={"c": job(200, age=19, **OUT)}), sis(60)], 0, 45.15)
case("own 17", [owner(extra={"c": job(500, age=17, **OUT)}), sis(60)], 0, 0)
case("own 21 beside sister", [owner(cost=90, extra={"c": job(200, age=21, **OUT)}), sis(60)], 27.09, 18.06)
case("charity carer", [owner(), fam(a={**IDLE, X: "CHARITY_CARER"}, b=job(300))], 0)
case("charity carer and grown son in unit", [owner(), fam(a={"age": 55, X: "CHARITY_CARER"}, b={"age": 54}, c={"age": 28})], LOW)
case("uncharitable carer", [owner(), fam(a=IDLE)], LOW)
# 1(6)
LODGER = {**IDLE, "rent_paid_as_lodger": 80 * W}
case("lodger", [owner(), fam(a=LODGER)], 0)
case("boarder at work", [owner(), fam(a=job(700, rent_paid_as_boarder=80 * W))], 0)
case("lodger family", [owner(), fam(a={**LODGER, "age": 58}, b={"age": 57}, c={"age": 28}, d=job(300, age=26))], 0)
case("lodger family not commercial", [owner(), fam(a={**LODGER, "age": 58, "householder_rent_agreement_type": "NON_COMMERCIAL"}, b={"age": 57}, c={"age": 28}, d=job(300, age=26))], 95)
case("sister pays board, husband, grown son", [owner(), fam(a={"age": 58, **REL, "rent_paid_as_boarder": 60 * W}, b={"age": 57}, c={"age": 28})], 2 * LOW)
case("lodger with claimant's own son in unit", [owner(), fam(a={**LODGER, "age": 60}, c={"age": 28, **REL})], LOW)
case("lodger's son own unit entered", [owner(), fam(a=LODGER), fam(c={"age": 28, X: "LODGER_HOUSEHOLD"})], 0)
case("lodger's son own unit entered but claimant's relative", [owner(), fam(a=LODGER), fam(c={"age": 28, X: "LODGER_HOUSEHOLD", **REL})], LOW)
case("lodger's son own unit not entered", [owner(), fam(a=LODGER), fam(c={"age": 28})], LOW)
case("son pays board, personal_rent", [owner(), fam(a={"age": 41, **REL, "personal_rent": 50 * W})], LOW)
case("son pays board, benunit_rent", [owner(), fam(unit={"benunit_rent": 50 * W}, a={"age": 41, **REL})], LOW)
case("son pays board, noncommercial known", [owner(), fam(a={"age": 41, "personal_rent": 50 * W, "householder_rent_agreement_type": "NON_COMMERCIAL"})], LOW)
case("son pays board + relative + noncommercial", [owner(), fam(a={"age": 41, **REL, "personal_rent": 50 * W, "householder_rent_agreement_type": "NON_COMMERCIAL"})], LOW)
case("son relative boarder and unpaid part", [owner(), fam(unit={"benunit_rent": 60 * W}, a={"age": 41, **REL, "rent_paid_as_boarder": 50 * W})], LOW)
case("son relative, commercial terms", [owner(), fam(a=job(300, **REL, rent_paid_as_boarder=50 * W, householder_rent_agreement_type="COMMERCIAL"))], 62.00)
case("owner's unit not head, sister pays board", [({"o": {"age": 78, "state_pension": 160 * W}}, owner()[1]), fam(a={"age": 41, "is_household_head": True, **REL})], LOW)
# 1(7)
case("co-owner couple", [owner(), fam(a={**IDLE, X: "CO_OWNER"}, b=job(300))], 0)
case("co-owner and grown daughter", [owner(), fam(a={"age": 60, X: "CO_OWNER"}, c={"age": 30})], LOW)
SHARE = {"liable_for_share_of_household_rent": True}
case("joint tenant couple", [owner(), fam(unit=SHARE, a=IDLE, b=job(300))], 0)
case("joint tenant's grown son", [owner(), fam(unit=SHARE, a={"age": 60}, c=job(300, age=30))], 62.00)
case("joint tenant's grown son, renting", [owner(), fam(unit=SHARE, a={"age": 60}, c=job(300, age=30))], 62.00, rent=0, tenure_type="RENT_FROM_COUNCIL")
case("neighbour with own bill", [owner(), fam(a={**IDLE, "personal_rent": 90 * W})], 0)
# 14(1), (2)
case("16 hours", [owner(150), fam(a=job(700, hours=16))], 126.65)
case("15.99 hours", [owner(150), fam(a=job(700, hours=15.99))], LOW)
case("aged 17 at work", [owner(150), fam(a=job(700, age=17))], 0)
case("costs below", [owner(12), fam(a=IDLE)], 12)
prev = LOW
for lim, amt in B.items():
    case(f"exactly {lim}", [owner(150), fam(a=job(lim))], amt)
    case(f"a penny under {lim}", [owner(150), fam(a=job(lim - 0.01))], prev)
    case(f"exactly {lim}, wage and interest", [owner(150), fam(a=job(lim - 10.07, savings_interest_income=10.07 * W))], amt)
    case(f"exactly {lim}, couple with pence", [owner(150), fam(a=job(lim - 60.37), b=job(60.37, hours=8))], amt)
    case(f"exactly {lim}, couple thirds", [owner(150), fam(a=job(lim - 60.33, savings_interest_income=3.21 * W), b=job(57.12, hours=8))], amt)
    prev = amt
# 14(3), (4)
case("couple, one works, joint", [owner(150), fam(a=job(200), b=job(100, hours=10))], 62.00)
case("two friends", [owner(150), fam(a=job(200)), fam(b=job(100, hours=10))], 45.15 + LOW)
case("couple, one exempt on pension credit", [owner(150), fam(a={"age": 72, "pension_credit_reported": 20 * W}, b={"age": 69})], LOW)
case("couple, one off sick with the higher", [owner(150), fam(a=job(700, statutory_sick_pay=100 * W), b=job(50, hours=20))], 126.65)
case("couple, student and worker", [owner(150), fam(a={"age": 30, "in_HE": True}, b=job(300, age=30))], 62.00)
# 14(5)
case("three owners", [owner(50), sis(30), sis(15, name="t"), fam(a=IDLE)], 10.34, 6.21, 3.10)
case("two owners, own son of one", [owner(50, extra={"c": {"age": 30}}), sis(50)], 9.83, 9.83)
case("friend of head only", [owner(50), sis(50), fam(unit={"non_dependant_normally_resides_with": "HOUSEHOLD_HEAD_FAMILY"}, a=IDLE)], LOW, 0)
case("friend of the other only", [owner(50), sis(50), fam(unit={"non_dependant_normally_resides_with": "OTHER_JOINT_OCCUPIERS"}, a=IDLE)], 0, LOW)
case("pupil grandchild of one", [owner(50, extra={"c": {"age": 18, **PUPIL}}), sis(50)], 0, LOW)
# 14(6)
for n, v in {"is_blind": True, "attendance_allowance": 72.65 * W, "dla_sc": 29.20 * W, "pip_dl": 73.90 * W, "armed_forces_independence_payment": 180 * W}.items():
    case(f"wife {n}", [pair(w={n: v}), fam(a=job(700))], 0)
    case(f"friend {n}", [pair(150), fam(a=job(700, **{n: v}))], 126.65)
case("own ADP Scotland", [owner(adp_daily_living=73.90 * W), fam(a=job(700))], 0, country="SCOTLAND")
case("own mobility only", [owner(pip_m=29.20 * W), fam(a=IDLE)], LOW)
case("own-family adult is blind", [owner(extra={"c": {"age": 30, "is_blind": True}})], LOW)
case("claimant exempt beside a joint owner who isn't", [owner(50, is_blind=True), sis(50), fam(a=IDLE)], 0, 9.83)
# 14(7)
case("home elsewhere", [owner(), fam(a=job(700, **{X: "HOME_ELSEWHERE"}))], 0)
case("home elsewhere, wife here", [owner(), fam(a=job(700, **{X: "HOME_ELSEWHERE"}), b=IDLE)], 95)
case("youth training", [owner(), fam(a={"age": 20, X: "YOUTH_TRAINING_ALLOWANCE"})], 0)
case("student 23 with job", [owner(150), fam(a=job(300, age=23, in_HE=True))], 0)
case("student 44 current_education only", [owner(), fam(a={"age": 44, "current_education": "POST_SECONDARY"})], 0)
case("student 70", [owner(), fam(a={"age": 70, "state_pension": 290 * W, "in_HE": True})], LOW)
case("student 64", [owner(), fam(a={"age": 64, "in_HE": True})], 0)
case("mother and pupil 18", [owner(), fam(a=IDLE, c={"age": 18, **PUPIL})], 2 * LOW)
case("mother and pupil 17", [owner(), fam(a=IDLE, c={"age": 17, **PUPIL})], LOW)
case("mother and university 18", [owner(), fam(a=IDLE, c={"age": 18, "in_HE": True})], LOW)
case("mother and worker 19 entered", [owner(150), fam(a=IDLE, c=job(300, age=19, **OUT))], LOW + 62)
for n in ("income_support_reported", "jsa_income_reported"):
    case(f"24 {n}", [owner(), fam(a={"age": 24, n: 70 * W})], 0)
    case(f"25 {n}", [owner(), fam(a={"age": 25, n: 70 * W})], LOW)
    case(f"25 {n} at work", [owner(150), fam(a=job(700, age=25, hours=20, **{n: 70 * W}))], LOW)
case("24 esa", [owner(), fam(a={"age": 24, "esa_income_reported": 90 * W})], 0)
case("24 esa support", [owner(), fam(a={"age": 24, "esa_income_reported": 90 * W, "esa_includes_support_component": True})], 0)
case("25 esa", [owner(), fam(a={"age": 25, "esa_income_reported": 90 * W})], LOW)
case("25 esa at work", [owner(150), fam(a=job(700, age=25, esa_income_reported=90 * W))], 126.65)
case("24 uc", [owner(), fam(a={"age": 24, "universal_credit_reported": 70 * W})], 0)
case("24 uc earning", [owner(), fam(a=job(50, hours=6, age=24, universal_credit_reported=50 * W))], LOW)
case("25 uc", [owner(), fam(a={"age": 25, "universal_credit_reported": 70 * W})], LOW)
case("couple 24 and 23 on uc, one reports", [owner(), fam(a={"age": 24, "universal_credit_reported": 110 * W}, b={"age": 23})], 0)
case("couple 24 and 23 on uc, one reports, claims", [owner(), fam(claim=True, a={"age": 24, "universal_credit_reported": 110 * W}, b={"age": 23})], 0)
case("couple 24 and 23 on uc, one reports, much interest", [owner(), fam(a={"age": 24, "universal_credit_reported": 10 * W}, b={"age": 23, "savings_interest_income": 100 * W})], 0)
case("couple 26 and 23 on uc", [owner(), fam(a={"age": 26, "universal_credit_reported": 110 * W}, b={"age": 23})], LOW)
case("couple 24 and 23 on jsa, one reports", [owner(), fam(a={"age": 24, "jsa_income_reported": 110 * W}, b={"age": 23})], 0)
case("24 no entry, no work", [owner(), fam(claim=True, a={"age": 24})], 0)
case("own 23 uc", [owner(extra={"c": {"age": 23, "universal_credit_reported": 70 * W}})], 0)
case("own 23 no entry", [owner(extra={"c": {"age": 23}})], LOW)
case("old brother on pension credit", [owner(), fam(claim=True, a={"age": 73, "state_pension": 150 * W})], 0)
case("old brother pension credit reported", [owner(), fam(a={"age": 73, "state_pension": 150 * W, "pension_credit_reported": 70 * W})], 0)
case("old brother too rich", [owner(), fam(claim=True, a={"age": 73, "state_pension": 290 * W})], LOW)
case("old brother doesn't claim", [owner(), fam(a={"age": 73, "state_pension": 150 * W})], LOW)
# 14(8): 340 is 62.00, 348 is 101.35
for n in ("dla_sc", "dla_m", "pip_dl", "pip_m", "attendance_allowance", "armed_forces_independence_payment"):
    case(f"340 and {n}", [owner(150), fam(a=job(340, **{n: 60 * W}))], 62.00)
for n in ("savings_interest_income", "dividend_income", "private_pension_income", "carers_allowance", "esa_contrib_reported", "iidb", "property_income", "self_employment_income", "maintenance_income", "individual_savings_account_interest_income", "bereavement_support_payment", "widowed_parents_allowance", "universal_credit_reported", "child_benefit_reported", "working_tax_credit_reported", "housing_benefit_reported", "jsa_contrib_reported", "incapacity_benefit", "sublet_income", "other_investment_income"):
    case(f"340 and 20 {n}", [owner(150), fam(a=job(340, **{n: 20 * W}))], 101.35)
case("340 and 20 csp", [owner(150), fam(a=job(340, carer_support_payment=20 * W))], 101.35, country="SCOTLAND")
case("340 and lone parent child benefit", [owner(150), fam(claim=True, a=job(330), k={"age": 6})], 101.35)
# 2(7)
for n in ("statutory_maternity_pay", "statutory_paternity_pay", "statutory_sick_pay", "maternity_allowance"):
    case(f"on leave {n}", [owner(150), fam(a=job(300, **{n: 100 * W}))], LOW)
# 14(7)(dd)
HA = dict(rent=100 * W, tenure_type="RENT_FROM_HA")
case("HB reported", [owner(150, housing_benefit_reported=80 * W), fam(a=job(700))], 0, **HA)
case("HB calculated", [owner(150), fam(a=IDLE)], 0, **HA)
case("HB calculated, income only passported by the costs", [owner(250, state_pension=0, private_pension_income=440 * W), fam(a=IDLE)], 0, **HA)
case("HB calculated, pupil 18", [owner(150), fam(a=IDLE, c={"age": 18, **PUPIL})], LOW, **HA)
case("HB calculated, student 70", [owner(150), fam(a={"age": 70, "state_pension": 290 * W, "in_HE": True})], LOW, **HA)
case("renting, no HB claim", [owner(150, unit={"claims_all_entitled_benefits": False, "would_claim_pc": True}), fam(a=IDLE)], LOW, **HA)
case("HB calculated, own 19 out of school, friend", [owner(150, extra={"c": {"age": 19, **OUT}}), fam(a=IDLE)], 0, **HA)
# 15
case("fraction of a penny", [owner(7801 / 52)], -0.02 + 7801 / 52 - 150)
# before April 2017 ESA; 2016-17 bands
case("2016 esa 24 no component", [owner(150), fam(a={"age": 24, "esa_income_reported": 60 * W, "esa_includes_support_component": False})], 0, year=2016)
case("2016 esa 24 support entered", [owner(150), fam(a={"age": 24, "esa_income_reported": 60 * W, "esa_includes_support_component": True})], 14.65, year=2016)
case("2016 253", [owner(150), fam(a=job(253))], 75.60, year=2016)
case("2016 252.99", [owner(150), fam(a=job(252.99))], 46.20, year=2016)
case("2015 woman 63 student", [owner(150), fam(a={"age": 63, "in_HE": True, "gender": "FEMALE", "state_pension": 290 * W})], 14.55, year=2015)
case("2015 man 63 student", [owner(150), fam(a={"age": 63, "in_HE": True, "gender": "MALE"})], 0, year=2015)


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
    if not ok or (award is not None and abs(pc[0] - award) > 0.006):
        return f"{name}: want {want} got {got} award {award} {pc.round(2).tolist()}"


@pytest.mark.parametrize("part", range(4))
def test_reader(part):
    names = list(C)[part::4]
    wrong = [r for r in map(check, names) if r]
    pytest.fail(f"{len(names)} homes, {len(wrong)} differ\n" + "\n".join(wrong), pytrace=False)
