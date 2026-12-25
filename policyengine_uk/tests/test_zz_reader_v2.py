"""Throwaway reader's tables for the Carer Additional Person Payment."""
import random
import numpy as np, pytest
from policyengine_uk import Simulation

N = "carer_additional_person_payment"

def one(year=2026, count=0, country="SCOTLAND", fam=None, hh=None, others=None, **p):
    people = {"p": {"age": 40, "care_hours": 35, "would_claim_carers_allowance": True, "carer_additional_people_count": count, **p}}
    people.update(others or {})
    return Simulation(situation={
        "people": {k: {a: {year: b} for a, b in v.items()} for k, v in people.items()},
        "benunits": {"b": {"members": list(people), "claims_all_entitled_benefits": {year: True}, **{a: {year: b} for a, b in (fam or {}).items()}}},
        "households": {"h": {"members": list(people), "country": {year: country}, "council_tax": {year: 2000}, **{a: {year: b} for a, b in (hh or {}).items()}}}})

KINDS = {
    "UC renter": dict(hh={"tenure_type": "RENT_FROM_COUNCIL", "rent": 6000}),
    "UC worker": dict(employment_income=9000, hh={"tenure_type": "RENT_FROM_COUNCIL", "rent": 6000}),
    "taxpayer": dict(private_pension_income=16000),
    "HB legacy": dict(fam={"would_claim_uc": False, "housing_benefit_reported": 3000}, hh={"tenure_type": "RENT_FROM_COUNCIL", "rent": 6000}, housing_benefit_reported=3000),
    "CTR working age": dict(private_pension_income=7000, fam={"would_claim_uc": False}),
    "PC pensioner": dict(age=72, state_pension=52 * 50),
    "PC pensioner HB": dict(age=72, state_pension=52 * 50, private_pension_income=11000, hh={"tenure_type": "RENT_FROM_COUNCIL", "rent": 6000}),
    "CTR pensioner": dict(age=72, state_pension=52 * 50, private_pension_income=14000),
    "ESA income": dict(esa_income_reported=3000, fam={"would_claim_uc": False}),
    "Income Support": dict(income_support_reported=3000, fam={"would_claim_uc": False}),
    "couple with child": dict(others={"q": {"age": 41, "employment_income": 20000}, "c": {"age": 6}}),
}

def test_a_every_variable():
    rows, skipped = [], set()
    for name, k in KINDS.items():
        k = dict(k); fam = k.pop("fam", None); hh = k.pop("hh", None); others = k.pop("others", None)
        a, b = (one(count=c, fam=fam, hh=hh, others=others, **k) for c in (0, 2))
        ch = []
        for v in a.tax_benefit_system.variables:
            try: x, y = (np.asarray(s.calculate(v, 2026)) for s in (a, b))
            except Exception: skipped.add(v); continue
            if x.dtype.kind in "fiub" and not np.array_equal(x, y, equal_nan=x.dtype.kind == "f"):
                ch.append(f"{v[:44]}:{float(np.sum(y.astype(float)-x.astype(float))):.2f}")
        info = " ".join(f"{v}={float(np.sum(b.calculate(v, 2026))):.0f}" for v in ("carer_support_payment", "universal_credit", "housing_benefit", "pension_credit", "council_tax_benefit", "income_tax", "esa_income", "income_support"))
        rows.append(f"## {name}: {info}"[:380]); line = " ".join(ch)
        rows += [line[i:i+370] for i in range(0, len(line), 370)][:4]
    rows.append(f"skipped {len(skipped)}: {sorted(skipped)[:8]}"[:380])
    pytest.fail("\n".join(["TABLE A"] + rows))

def test_b_drawn_and_rates():
    rng = random.Random(3606); rows = []
    for y in (2015, 2020, 2024, 2025, 2026, 2027, 2028, 2030, 2032):
        s = {"people": {}, "benunits": {}, "households": {}}; want_n = []; sup = []
        for i in range(240):
            c = ["SCOTLAND", "SCOTLAND", "ENGLAND", "WALES", "NORTHERN_IRELAND"][i % 5]
            q = {"age": rng.choice([15, 16, 17, 30, 66, 72, 80]), "care_hours": rng.choice([0, 34, 35, 80]), "would_claim_carers_allowance": rng.random() < .9,
                 "employment_income": rng.choice([0, 204 * 52, 204 * 52 + 60, 30000, 0]), "carer_additional_people_count": rng.choice([-1, 0, 1, 1, 2, 4])}
            if q["age"] >= 66: q["state_pension"] = 52 * rng.choice([0, 50, 86.44, 86.45, 86.46, 200])
            if rng.random() < .2: q["carer_support_payment"] = rng.choice([0, 86.45 * 13, 86.45 * 26, 86.45])
            s["people"][str(i)] = {k: {y: v} for k, v in q.items()}; want_n.append(max(0, q["carer_additional_people_count"]))
            s["benunits"][str(i)] = {"members": [str(i)]}; s["households"][str(i)] = {"members": [str(i)], "country": {y: c}}
        sim = Simulation(situation=s); p = sim.tax_benefit_system.parameters(y).gov.social_security_scotland
        got = np.asarray(sim.calculate(N, y), float); csp = np.asarray(sim.calculate("carer_support_payment", y), float); ss = np.asarray(sim.calculate("scottish_carer_supplement", y), float)
        r, sr = p.carer_additional_person_payment.rate, p.carer_support_payment.supplement
        weeks = ss / sr if sr else np.zeros(240)
        exp = weeks * r * np.array(want_n)
        rows.append(f"{y} rate {r} supplement {sr} csp {p.carer_support_payment.rate} paid {int((got>0).sum())} max {got.max():.2f} wrong {int((abs(got-exp)>.02).sum())} paid without csp {int(((got>0)&(csp<=0)).sum())} net {float(sim.calculate('household_net_income', y).sum()):.2f}")
    pytest.fail("\n".join(["TABLE B"] + rows))

def test_c_oxford_after_a_move():
    rows = []
    for housing in range(9500, 10200, 100):
        r = []
        for n in (0, 1, 2):
            sim = one(count=n, country="ENGLAND", age=35, care_hours=0, is_carer_for_benefits=True, carers_allowance=0, would_claim_carers_allowance=False,
                      carer_support_payment=1123.85, scottish_carer_supplement=152.10,
                      others={"c": {"age": 5}, "d": {"age": 8}}, fam={"would_claim_uc": True, "uc_housing_costs_element": housing, "uc_deduction_rate": 0},
                      hh={"local_authority": "OXFORD", "council_tax": 1800, "savings": 0})
            r.append(f"n={n} capp {float(sim.calculate(N,2026).sum()):.2f} other {float(sim.calculate('oxford_council_tax_reduction_universal_credit_other_income',2026)[0]):.2f} income/wk {float(sim.calculate('oxford_council_tax_reduction_universal_credit_income',2026)[0])/52:.2f} ctr {float(sim.calculate('oxford_council_tax_reduction',2026)[0]):.2f}")
        rows.append(f"{housing}: " + " | ".join(r))
    a, b = one(count=0), one(count=2)
    for v in ("pre_budget_change_household_benefits", "pre_budget_change_household_net_income", "household_benefits"):
        rows.append(f"{v} {float(b.calculate(v,2026)[0]-a.calculate(v,2026)[0]):.2f}")
    r = one(count=1); 
    try: rows.append(f"2027 with 2026 inputs only: count {r.calculate('carer_additional_people_count', 2027)[0]} capp {r.calculate(N, 2027)[0]:.2f} csp {r.calculate('carer_support_payment', 2027)[0]:.2f} care_hours {r.calculate('care_hours', 2027)[0]}")
    except Exception as e: rows.append(repr(e)[:300])
    pytest.fail("\n".join(["TABLE C"] + rows))
