"""Throwaway."""

import pytest

from policyengine_uk import Simulation


def one(**p):
    c = p.pop("country", "SCOTLAND")
    p = {**dict(age=40, care_hours=35, would_claim_carers_allowance=True, carer_additional_people_count=1), **p}
    s = Simulation(situation={"people": {"p": {k: {2026: v} for k, v in p.items()}}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "country": {2026: c}}}})
    return [round(float(s.calculate(n, 2026)[0]), 2) for n in ("carer_support_payment", "carer_additional_person_payment")]


def test_cases():
    o = [
        f"ESA 40wk {one(esa_contrib=3822.0)} 47wk {one(esa_contrib=4490.85)} 27wk {one(esa_contrib=2579.85)} 26wk {one(esa_contrib=2484.30)} 10wk {one(esa_contrib=955.5)}",
        f"JSA 26wk {one(jsa_contrib=2484.30)}",
        f"MA 39 at 100 {one(maternity_allowance=3900.0)} at 80 {one(maternity_allowance=3120.0)} at 57 {one(maternity_allowance=2223.0)} at 30 {one(maternity_allowance=1170.0)}",
        f"WPA 28wk {one(widowed_parents_allowance=4386.2)}",
        f"mover 13wk then ESA 30wk {one(country='ENGLAND', esa_contrib=2866.5, carer_support_payment=1123.85)}; mover 13wk with ESA in 10 of them {one(country='ENGLAND', esa_contrib=40 * 95.55, carer_support_payment=3 * 86.45)}",
        f"pension 80 all year {one(age=72, state_pension=4160.0)} none {one()}",
        f"pension 120 x 40wk, weeks 12 only {one(age=72, state_pension=4800.0, carer_additional_person_weeks=12)}; with payment {one(age=72, state_pension=4800.0, carer_additional_person_weeks=12, carer_support_payment=1037.40)}",
    ]
    pytest.fail(" ; ".join(o), pytrace=False)
