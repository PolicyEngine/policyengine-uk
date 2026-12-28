import pytest
from policyengine_uk import Simulation

Y = 2026
TAX = "income_tax_before_winter_fuel_payment_charge"


def tax(his, hers, claim=True, him=None, her=None, **family):
    people = {
        "h": {"age": 93, "gender": "MALE", "private_pension_income": his, "would_claim_marriage_allowance": True} | (him or {}),
        "w": {"age": 85, "gender": "FEMALE", "private_pension_income": hers, "would_claim_marriage_allowance": True} | (her or {}),
    }
    family = {"is_married": True} | ({"claims_married_couples_allowance": True} if claim else {}) | family
    s = Simulation(situation={
        "people": {n: {k: ({Y: v} if k != "date_of_birth" else {Y: v}) for k, v in p.items()} for n, p in people.items()},
        "benunits": {"b": {"members": ["h", "w"]} | {k: {Y: v} for k, v in family.items()}},
        "households": {"o": {"members": ["h", "w"]}},
    })
    return round(float(s.calculate(TAX, Y).sum()), 2)


def test_print():
    out = {}
    young = {"age": 91}
    out["91, born 1 Jan 1935: no claim"] = tax(30_000, 5_000, False, young)
    out["91, born 1 Jan 1935: claim"] = tax(30_000, 5_000, True, young)
    out["91, born 1 Jan 1935: claim + date_of_birth"] = tax(30_000, 5_000, True, {"age": 91, "date_of_birth": 19350101})
    out["later marriage, his 12,000 hers 30,000: no claim"] = tax(12_000, 30_000, False)
    out["same: claim, husband true"] = tax(12_000, 30_000, True)
    out["same: claim, husband false"] = tax(12_000, 30_000, True, married_couples_allowance_goes_to_husband=False)
    out["same, before 2005, relief transferred: her amount entered"] = tax(12_000, 30_000, False, her={"married_couples_allowance": 11_700})
    out["married in March 2027: no claim"] = tax(30_000, 34_000, False)
    out["married in March 2027: claim"] = tax(30_000, 34_000, True)
    out["married in March 2027: 1/12 entered"] = tax(30_000, 34_000, False, him={"married_couples_allowance": 975})
    out["wide gap, no is_claimant_or_partner: claim"] = tax(30_000, 34_000, True, her={"age": 60})
    out["wide gap: claim + is_claimant_or_partner"] = tax(30_000, 34_000, True, him={"is_claimant_or_partner": True}, her={"age": 60, "is_claimant_or_partner": True})
    pytest.fail("\n".join(f"{k}: {v}" for k, v in out.items()), pytrace=False)
