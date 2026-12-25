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
    "HB legacy": dict(fam={"would_claim_uc": False}, hh={"tenure_type": "RENT_FROM_COUNCIL", "rent": 6000}, housing_benefit_reported=3000),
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

