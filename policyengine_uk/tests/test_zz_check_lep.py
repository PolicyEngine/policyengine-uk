import random


def couples(y):
    r = random.Random(777 + y)
    out = []
    for i in range(80):
        region = r.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"])
        pay = r.choice([r.randrange(1257000, 1500000), r.randrange(1300000, 2600000), r.randrange(3600000, 3760000)]) / 100
        paid = r.choice([r.randrange(5000, 60000), r.randrange(60000, 250000)]) / 100
        at = pay - paid * r.choice([0, 0.5, 1, 1, 1.2]) + r.choice([-0.01, 0, 0.01, 5, -5, 300, -300])
        old = y - 1934
        him = {"age": old, "gender": "MALE", "private_pension_income": round(at, 2)}
        her = {"age": 73, "gender": "FEMALE", "employment_income": pay, "employee_pension_contributions": paid}
        if i % 5 == 4:
            him |= {"age": 74, "employment_income": him["private_pension_income"], "employee_pension_contributions": round(paid / 2, 2)}
            del him["private_pension_income"]
            her = {"age": old, "gender": "FEMALE", "private_pension_income": pay}
        claims = {"claims_married_couples_allowance": r.random() < 0.9, "married_couples_allowance_goes_to_husband": r.random() < 0.25}
        out.append((region, [him, her], claims))
    return out


import numpy as np
import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("y", [2024, 2025, 2026])
def test_couples(y):
    p, b, h = {}, {}, {}
    for i, (region, adults, claims) in enumerate(couples(y)):
        names = [f"p{i}_{j}" for j in (0, 1)]
        for n, a in zip(names, adults):
            p[n] = {k: {y: v} for k, v in a.items()} | {"is_claimant_or_partner": {y: True}}
        b[f"b{i}"] = {"members": names, "is_married": {y: True}} | {k: {y: v} for k, v in claims.items()}
        h[f"h{i}"] = {"members": names, "region": {y: region}}
    s = Simulation(situation={"people": p, "benunits": b, "households": h})
    tax = s.calculate("income_tax_before_winter_fuel_payment_charge", y)
    lep = s.calculate("low_earners_pension_payment", y)
    pytest.fail(f"\n@L@{y}\n" + "\n".join("@V@" + ",".join(f"{t:.2f}:{l:.2f}" for t, l in zip(tax[k:k + 20], lep[k:k + 20])) for k in range(0, 160, 20)), pytrace=False)
