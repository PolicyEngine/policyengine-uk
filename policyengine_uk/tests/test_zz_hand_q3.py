"""Throwaway: hand homes, each in its own simulation."""
import pytest
from policyengine_uk import Simulation

W = "employment_income"
PEN = dict(would_claim_housing_benefit=True, would_claim_uc=False)
ROWS = [
    # name, year, region, married, people, household facts, person entries checked
    ("table 12570", 2026, "LONDON", False, [{"age": 45, W: 12570, "gift_aid": 1000}], {}),
    ("table 13570", 2026, "LONDON", False, [{"age": 45, W: 13570, "gift_aid": 1000}], {}),
    ("table 30000", 2026, "LONDON", False, [{"age": 45, W: 30000, "gift_aid": 1000}], {}),
    ("EIS", 2026, "LONDON", True, [{"age": 45, W: 20000, "gift_aid": 1000, "other_tax_credits": 1200}, {"age": 45}], {}),
    ("CGT auto", 2024, "WALES", False, [{"age": 45, "capital_gains": 13000, "gift_aid": 7200}], {}),
    ("CGT 1000", 2024, "WALES", False, [{"age": 45, "capital_gains": 13000, "gift_aid": 7200, "capital_gains_tax": 1000}], {}),
    ("CGT 1800", 2024, "WALES", False, [{"age": 45, "capital_gains": 13000, "gift_aid": 7200, "capital_gains_tax": 1800}], {}),
    ("negative gift", 2026, "LONDON", False, [{"age": 45, W: 55000, "gift_aid": -1000}], {}),
    ("lone 0", 2026, "LONDON", False, [{"age": 40, W: 12570}, {"age": 6}], {}),
    ("lone 1000", 2026, "LONDON", False, [{"age": 40, W: 12570, "gift_aid": 1000}, {"age": 6}], {}),
    ("lone 1000 reported 250", 2026, "LONDON", False, [{"age": 40, W: 12570, "gift_aid": 1000, "employment_income_tax_paid": 250}, {"age": 6}], {}),
    ("lone 10056 reported 2514", 2026, "LONDON", False, [{"age": 40, W: 12570, "gift_aid": 10056, "employment_income_tax_paid": 2514}, {"age": 6}], {}),
    ("dividends 45000 in 2015", 2015, "LONDON", False, [{"age": 45, W: 20000, "dividend_income": 50000}], {}),
    ("trader 0", 2026, "LONDON", False, [{"age": 40, "self_employment_income": 12570}, {"age": 1}], {}),
    ("trader 1000", 2026, "LONDON", False, [{"age": 40, "self_employment_income": 12570, "gift_aid": 1000}, {"age": 1}], {}),
    ("PC 11000 0", 2026, "LONDON", False, [{"age": 72, "state_pension": 11000}], {}),
    ("PC 11000 1000", 2026, "LONDON", False, [{"age": 72, "state_pension": 11000, "gift_aid": 1000}], {}),
    ("PC 11000 wages 300 gift 0", 2026, "LONDON", False, [{"age": 72, "state_pension": 11000, W: 300}], {}),
    ("PC 11000 wages 300 gift 1000", 2026, "LONDON", False, [{"age": 72, "state_pension": 11000, W: 300, "gift_aid": 1000}], {}),
    ("  same, deduction 250 entered", 2026, "LONDON", False, [{"age": 72, "state_pension": 11000, W: 300, "gift_aid": 1000, "legacy_means_test_deducted_income_tax": 250}], {}),
    ("PC 9000 profit 2000 gift 0", 2026, "WALES", False, [{"age": 72, "state_pension": 9000, "self_employment_income": 2000}], {}),
    ("PC 9000 profit 2000 gift 1000", 2026, "WALES", False, [{"age": 72, "state_pension": 9000, "self_employment_income": 2000, "gift_aid": 1000}], {}),
    ("HB+CTR couple 0", 2026, "LONDON", True, [{"age": 75, "state_pension": 10000, "private_pension_income": 6000}, {"age": 72, "state_pension": 5000}], dict(rent=6000)),
    ("HB+CTR couple 4000", 2026, "LONDON", True, [{"age": 75, "state_pension": 10000, "private_pension_income": 6000, "gift_aid": 4000}, {"age": 72, "state_pension": 5000}], dict(rent=6000)),
    ("saver no gift", 2026, "LONDON", False, [{"age": 50, W: 10000, "personal_pension_contributions": 2000}], {}),
    ("saver gift 1000", 2026, "LONDON", False, [{"age": 50, W: 10000, "personal_pension_contributions": 2000, "gift_aid": 1000}], {}),
    ("saver gift 1000, 1600 entered", 2026, "LONDON", False, [{"age": 50, W: 10000, "personal_pension_contributions": 1600, "gift_aid": 1000}], {}),
    ("MA couple, partner pension 12570 gift 1000, child, rent 9000", 2026, "LONDON", True, [{"age": 45, "private_pension_income": 12570, "gift_aid": 1000}, {"age": 45, W: 20000}, {"age": 5}], dict(rent=9000)),
]


def test_hand():
    lines = []
    for name, y, region, married, people, home in ROWS:
        old = people[0]["age"] >= 70
        ids = [f"p{i}" for i in range(len(people))]
        s = Simulation(situation=dict(
            people={i: {k: {y: v} for k, v in d.items()} for i, d in zip(ids, people)},
            benunits={"b": {"members": ids, "is_married": {y: married}, "would_claim_uc": {y: not old}, "would_claim_housing_benefit": {y: old}}},
            households={"h": {"members": ids, "region": {y: region}, "council_tax": {y: 1400}, "tenure_type": {y: "RENT_FROM_COUNCIL" if home else "OWNED_OUTRIGHT"}, **{k: {y: v} for k, v in home.items()}}}))
        g = lambda v, **k: round(float(s.calculate(v, y, **k).sum()), 2)
        lines.append(f"HAND|{y} {name}|IT {g('income_tax')}|UC {g('universal_credit')}|PC {g('pension_credit')}|HB {g('housing_benefit')}|CTR {g('council_tax_reduction')}|NI {g('national_insurance')}|HNI {g('household_net_income')}")
    pytest.fail("\n".join(lines), pytrace=False)
