import numpy as np
import pytest

from policyengine_uk import Simulation

C = "claims_married_couples_allowance"
H = "married_couples_allowance_goes_to_husband"
OUT = ("income_tax_before_winter_fuel_payment_charge", "low_earners_pension_payment", "marriage_allowance_tax_reduction", "makes_marriage_allowance_election")
HOME = ("pension_credit", "council_tax_reduction", "housing_benefit", "household_net_income")


def run(y, him, her, family, region="LONDON", **house):
    s = Simulation(situation={
        "people": {"h": {k: {y: v} for k, v in ({"gender": "MALE"} | him).items()}, "w": {k: {y: v} for k, v in ({"gender": "FEMALE"} | her).items()}},
        "benunits": {"b": {"members": ["h", "w"]} | {k: {y: v} for k, v in ({"is_married": True, "would_claim_pc": True} | family).items()}},
        "households": {"o": {"members": ["h", "w"], "region": {y: region}, "council_tax": {y: 1500}} | {k: {y: v} for k, v in house.items()}},
    })
    return [[round(float(x), 2) for x in s.calculate(n, y)] for n in OUT] + [[round(float(x), 2) for x in s.calculate(n, y, map_to="household")] for n in HOME]


def test_print():
    out = []

    def show(label, *a, **k):
        try:
            out.append(f"{label}: {run(*a, **k)}")
        except Exception as e:
            out.append(f"{label}: {type(e).__name__} {str(e)[:90]}")

    for claim in ({}, {C: True}):
        t = "claim" if claim else "none"
        for pension in (15_000, 17_000):
            show(f"PC {pension} {t}", 2026, {"age": 93, "private_pension_income": pension}, {"age": 88}, claim)
        show(f"rent {t}", 2026, {"age": 93, "private_pension_income": 24_000}, {"age": 88}, claim, rent=9_000, tenure_type="RENT_FROM_COUNCIL")
        for his, hers in ((8_000, 24_000), (24_000, 8_000), (12_000, 30_000), (12_570, 30_000)):
            for hus in (True, False):
                show(f"{his}/{hers} husband={hus} {t}", 2026, {"age": 93, "private_pension_income": his, "would_claim_marriage_allowance": True}, {"age": 88, "private_pension_income": hers, "would_claim_marriage_allowance": True}, claim | {H: hus})
        for age in (30, 60, 91, 92):
            show(f"ages {age}/{age - 3} 8,000/24,000 {t}", 2026, {"age": age, "private_pension_income": 8_000, "would_claim_marriage_allowance": True}, {"age": age - 3, "private_pension_income": 24_000, "would_claim_marriage_allowance": True}, claim)
        for region in ("SCOTLAND", "WALES"):
            for pay, c in ((13_500, 1_350), (14_000, 1_500), (20_000, 2_000), (12_700, 900)):
                show(f"{region} pay {pay} less {c} {t}", 2025, {"age": 91, "private_pension_income": pay - c + 50}, {"age": 73, "employment_income": pay, "employee_pension_contributions": c}, claim | {H: False})
    entered = {"makes_marriage_allowance_election": True}
    show("entered election beside a claim", 2026, {"age": 93, "private_pension_income": 8_000} | entered, {"age": 88, "private_pension_income": 24_000}, {C: True})
    show("entered election, no claim", 2026, {"age": 93, "private_pension_income": 8_000} | entered, {"age": 88, "private_pension_income": 24_000}, {})
    show("entered election, claim false", 2026, {"age": 93, "private_pension_income": 8_000} | entered, {"age": 88, "private_pension_income": 24_000}, {C: False})
    show("entered relinquished beside a claim", 2026, {"age": 93, "private_pension_income": 8_000, "marriage_allowance_relinquished": 1_260}, {"age": 88, "private_pension_income": 24_000}, {C: True})
    pytest.fail("\n".join(out), pytrace=False)
