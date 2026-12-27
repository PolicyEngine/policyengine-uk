"""Throwaway probes. Not for merging."""


def home(y, people, unit=None, **hh):
    names = [f"p{i}" for i in range(len(people))]
    s = {
        "people": {n: {k: {y: v} for k, v in p.items()} for n, p in zip(names, people)},
        "benunits": {"b": {"members": names, "would_claim_uc": {y: False}, **{k: {y: v} for k, v in (unit or {}).items()}}},
        "households": {"h": {"members": names, "region": {y: hh.pop("region", "NORTH_WEST")}, **{k: {y: v} for k, v in hh.items()}}},
    }
    return dict(kind="probe", y=y, situation=s)


def ad(pay=0, hours=0, wtc=0, ctc=1, **k):
    return {"age": 35, "employment_income": pay, "weekly_hours": hours, "child_tax_credit_reported": ctc, "working_tax_credit_reported": wtc, **k}


def second(pay=0, hours=0, **k):
    return {"age": 36, "employment_income": pay, "weekly_hours": hours, **k}


PREV = "tax_credits_previous_year_income"
FEB = "cost_of_living_payment_february_2023_award"
COUNCIL = dict(tenure_type="RENT_FROM_COUNCIL")
P = {}
for tag, u in (("", {}), ("+no", {FEB: "HAD_NO_AWARD"}), ("+had", {FEB: "HAD_AWARD"})):
    for cost in (3125, 10000):
        P[f"tfc23_{cost}{tag}"] = home(2023, [ad(10000, 10), second(16552.90, 10), {"age": 4, "childcare_expenses": cost}], u, region="LONDON")
    P[f"scot23{tag}"] = home(2023, [ad(10000, 10), second(16552, 10), {"age": 4}], u, region="SCOTLAND")
    P[f"scot23fell{tag}"] = home(2023, [ad(10000, 10), second(16552, 10), {"age": 4}], {**u, PREV: 35000}, region="SCOTLAND")
    P[f"colp_yes{tag}"] = home(2023, [ad(10000, 10), {"age": 8}], u)
    P[f"colp_none{tag}"] = home(2023, [ad(50000, 35), {"age": 8}], u)
P["tfc24"] = home(2024, [ad(10000.02, 10), second(18362.18, 10), {"age": 5, "childcare_expenses": 10000}], region="SCOTLAND")
P["tfc24_1625"] = home(2024, [ad(10000.02, 10), second(18362.18, 10), {"age": 5, "childcare_expenses": 3125}], region="WALES")
for a in (77, 80):
    P[f"tv{a}"] = home(2024, [ad(0, 30, 1, 0, age=a, private_pension_income=7892, pension_credit_reported=1)])
P["tv77x"] = home(2024, [ad(0, 30, 1, 0, age=77, private_pension_income=7892)])
for h in (16, 30, 35):
    for region in ("NORTH_WEST", "LONDON"):
        P[f"hb{h}{region[0]}"] = home(2024, [ad(16000, h, 1, housing_benefit_reported=1), {"age": 8}], rent=9200, region=region, **COUNCIL)
for y in (2022, 2024):
    P[f"ni{y}"] = home(y, [ad(0, 0, housing_benefit_reported=1), {"age": 6}, {"age": 9}, {"age": 12}], rent=20000, region="NORTHERN_IRELAND", **COUNCIL)
    P[f"ni{y}is"] = home(y, [ad(0, 0, housing_benefit_reported=1, income_support_reported=1), {"age": 3}, {"age": 9}, {"age": 12}], rent=20000, region="NORTHERN_IRELAND", **COUNCIL)
for w in (1, 10, 40, 53, 100, 105, 157):
    P[f"cc53_{w}"] = home(2024, [ad(12000, 30, 1), {"age": 8, "childcare_expenses": 53 * w}])
P["cc_month450"] = home(2024, [ad(12000, 30, 1), {"age": 8, "childcare_expenses": 5400}])
P["cc52_100"] = home(2024, [ad(12000, 30, 1), {"age": 8, "childcare_expenses": 5200}])
P["cc_2x10400"] = home(2024, [ad(12000, 30, 1), {"age": 5, "childcare_expenses": 10400}, {"age": 5, "childcare_expenses": 10400}])
P["cc_2x23"] = home(2023, [ad(0, 30, 1), {"age": 5, "childcare_expenses": 10400}, {"age": 5, "childcare_expenses": 10400}])
P["cc_5201"] = home(2024, [ad(12000, 30, 1), {"age": 5, "childcare_expenses": 5201}])
for y in (2015, 2016, 2018, 2020, 2021, 2022, 2024):
    baby = {"age": 0, "date_of_birth": y * 10000 + 1006}
    dis = {**baby, "is_disabled_for_benefits": True}
    sev = {**dis, "is_severely_disabled_for_benefits": True}
    P[f"baby{y}"] = home(y, [ad(), baby])
    P[f"twins{y}"] = home(y, [ad(), baby, baby])
    P[f"babysev{y}"] = home(y, [ad(), sev])
    P[f"babydis{y}"] = home(y, [ad(), dis])
    P[f"babywork{y}"] = home(y, [ad(6000, 30, 1), baby])
    P[f"twinsev{y}"] = home(y, [ad(6000, 16, 1), sev, sev])
P["worker35"] = home(2024, [ad(14000, 30, 1, 0)])
P["worker35e"] = home(2024, [ad(14000, 30, 1, 0)], {PREV: 18000})
P["sick"] = home(2024, [ad(20000, 0, statutory_sick_pay=1000), {"age": 8}])
P["sicke"] = home(2024, [ad(20000, 0, statutory_sick_pay=1000), {"age": 8}], {PREV: 20000})
for a, b in ((20000, 24000), (24000, 20000)):
    P[f"lp{a}_{b}"] = home(2024, [ad(b, 30, 1), {"age": 8}])
    P[f"lp{a}_{b}e"] = home(2024, [ad(b, 30, 1), {"age": 8}], {PREV: a})
for t, u in (("", {}), ("e", {PREV: 17500})):
    P[f"gift{t}"] = home(2024, [ad(13750, 20, 1, gift_aid=160), {"age": 2}], u)
for t, u in (("", {}), ("e", {PREV: 29700})):
    P[f"ctc27200{t}"] = home(2024, [ad(27200, 0), {"age": 8}], u)
for t, u in (("", {}), ("e", {PREV: 30000})):
    P[f"pens{t}"] = home(2024, [ad(22000, 0, employee_pension_contributions_reported=2000), {"age": 8}], u)
P["ctc28360"] = home(2024, [ad(28360, 0), {"age": 5}])
P["ctc0"] = home(2024, [ad(0, 0), {"age": 5}])
P["wtc0"] = home(2024, [ad(0, 30, 1, 0)])
P["scot22"] = home(2022, [ad(9600.02, 10), second(14508.06, 10), {"age": 4}], region="SCOTLAND")
P["pcouple"] = home(2024, [ad(0, 30, 1, 0, age=70, private_pension_income=11360, pension_credit_reported=1), second(0, 0, age=70)])
P["is_prev"] = home(2024, [ad(0, 0, income_support_reported=1), {"age": 3}], {PREV: 40000})
P["ctc17500"] = home(2024, [ad(17500, 0), {"age": 8}])
P["neg"] = home(2024, [ad(24000, 30, 1), {"age": 8}], {PREV: -5})
P["zero"] = home(2024, [ad(24000, 30, 1), {"age": 8}], {PREV: 0})
P["two_units"] = home(2024, [ad(24000, 30, 1), {"age": 8}], {PREV: 20000})
