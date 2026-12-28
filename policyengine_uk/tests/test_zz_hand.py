"""Throwaway: the homes that the description names, each in its own simulation."""
import pytest
from policyengine_uk import Simulation

W, L, C = "employment_income", "LONDON", "personal_pension_contributions"
def couple(gift, **more):
    return [dict(age=75, private_pension_income=6150.49, state_pension=10004.35, gift_aid=gift, **more), dict(age=72, private_pension_income=2598.42, state_pension=3892.94)]
RENT = dict(rent=4719.98)
ROWS = [
    ("PC 0", 0, [dict(age=72, state_pension=11000)], {}, {}),
    ("PC 1000", 0, [dict(age=72, state_pension=11000, gift_aid=1000)], {}, {}),
    ("PC wage", 0, [{"age": 72, "state_pension": 11000, W: 300, "gift_aid": 1000}], {}, {}),
    ("PC wage entered", 0, [{"age": 72, "state_pension": 11000, W: 300, "gift_aid": 1000, "legacy_means_test_deducted_income_tax": 250}], {}, {}),
    ("saver", 0, [{"age": 50, W: 10000, C: 2000, "gift_aid": 1000}], {}, {}),
    ("saver no gift", 0, [{"age": 50, W: 10000, C: 2000}], {}, {}),
    ("CTR couple", 1, couple(2417.71), RENT, {}),
    ("CTR couple, award entered", 1, couple(2417.71), RENT, dict(council_tax_benefit=978.49)),
    ("CTR couple, tax entered", 1, couple(2417.71, council_tax_reduction_income_tax_on_other_counted_income=604.43), RENT, {}),
    ("trader 0", 0, [dict(age=40, self_employment_income=12570), dict(age=1)], {}, {}),
    ("trader 1000", 0, [dict(age=40, self_employment_income=12570, gift_aid=1000), dict(age=1)], {}, {}),
    ("employee 1000", 0, [{"age": 40, W: 12570, "gift_aid": 1000}, dict(age=6)], {}, {}),
    ("employee 1000 paid 250", 0, [{"age": 40, W: 12570, "gift_aid": 1000, "employment_income_tax_paid": 250}, dict(age=6)], {}, {}),
    ("MA couple", 1, [dict(age=45, private_pension_income=12570, gift_aid=1000), {"age": 45, W: 20000}, dict(age=5)], dict(rent=9000), {}),
    ("EIS", 1, [{"age": 45, W: 20000, "gift_aid": 1000, "other_tax_credits": 1200}, dict(age=45)], {}, {}),
    ("negative", 0, [{"age": 45, W: 55000, "gift_aid": -1000}], {}, {}),
    ("99", 0, [{"age": 45, W: 13570, "gift_aid": 1000}], {}, {}),
]


def test_hand():
    lines, y = [], 2026
    for name, married, people, home, unit in ROWS:
        old = people[0]["age"] >= 70
        ids = [f"p{i}" for i in range(len(people))]
        s = Simulation(situation=dict(
            people={i: {k: {y: v} for k, v in d.items()} for i, d in zip(ids, people)},
            benunits={"b": {"members": ids, "is_married": {y: bool(married)}, "would_claim_uc": {y: not old}, "would_claim_housing_benefit": {y: old}, **{k: {y: v} for k, v in unit.items()}}},
            households={"h": {"members": ids, "region": {y: L}, "council_tax": {y: 1400}, "tenure_type": {y: "RENT_FROM_COUNCIL" if home else "OWNED_OUTRIGHT"}, **{k: {y: v} for k, v in home.items()}}}))
        g = lambda v: round(float(s.calculate(v, y).sum()), 2)
        try:
            lines.append(f"HAND|{name}|IT {g('income_tax')}|UC {g('universal_credit')}|PC {g('pension_credit')}|HB {g('housing_benefit')}|CTR {g('council_tax_reduction')}|HNI {g('household_net_income')}")
        except Exception as e:
            lines.append(f"HAND|{name}|{type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(lines), pytrace=False)
