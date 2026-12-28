"""Throwaway: a wider run of the drawn couples, and what the newer base touches."""
import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system
from policyengine_uk.tests import test_blind_and_married_allowances as own

DRAWS = [(y, n) for y in (2015, 2020, 2026) for n in range(12)] + [(2026, 12)]


@pytest.mark.parametrize("year, draw", DRAWS)
def test_drawn_couples(year, draw, monkeypatch):
    real = np.random.default_rng
    monkeypatch.setattr(np.random, "default_rng", lambda seed=None: real([draw, year, 3564]))
    own.test_the_right_spouse_and_amount_to_the_penny(year, system)


@pytest.mark.parametrize("his, recipient", [(500.03, "wife"), (500.04, None), (500.05, "husband")])
def test_a_loss_on_lettings_comes_off_lodger_receipts(his, recipient):
    # 9,000.07 - 7,500 = 1,500.07 over the limit, less the loss of 1,000.03 = 500.04.
    wife = {"rent_a_room_receipts": 9_000.07, "property_income": -1_000.03}
    s = own.couple_with(2026, wife, {"private_pension_income": his})
    assert (s.calculate(own.CLAIM, 2026) > 0).tolist() == [recipient == "husband", recipient == "wife"]


def test_basic_rate_of_100_percent_gives_no_gift_relief():
    s = Simulation(
        situation={
            "people": {
                "h": {"age": {2026: 92}, "gender": {2026: "MALE"}, "private_pension_income": {2026: 45_000}, "gift_aid": {2026: 800}},
                "w": {"age": {2026: 88}, "gender": {2026: "FEMALE"}},
            },
            "benunits": {"b": {"members": ["h", "w"], "is_married": {2026: True}, "claims_married_couples_allowance": {2026: True}}},
            "households": {"o": {"members": ["h", "w"]}},
        },
        reform={"gov.hmrc.income_tax.rates.uk[0].rate": {"2026": 1.0}},
    )
    # 11,700 - (45,000 - 39,200) / 2 = 8,800
    assert s.calculate(own.CLAIM, 2026).tolist() == pytest.approx([8_800, 0], abs=0.01)


def two_couples(claims, pc=True):
    """A couple of 92 and 88 and a working couple under one roof."""
    y = 2026
    p = {
        "h": {"age": 92, "gender": "MALE", "private_pension_income": 20_000},
        "w": {"age": 88, "gender": "FEMALE", "private_pension_income": 3_000},
        "a": {"age": 40, "gender": "MALE", "employment_income": 9_000},
        "b": {"age": 38, "gender": "FEMALE", "employment_income": 30_000},
    }
    claim = {"claims_married_couples_allowance": {y: True}} if claims else {}
    return Simulation(
        situation={
            "people": {n: {k: {y: v} for k, v in e.items()} | {"would_claim_marriage_allowance": {y: True}} for n, e in p.items()},
            "benunits": {
                "old": {"members": ["h", "w"], "is_married": {y: True}, "would_claim_pc": {y: pc}} | claim,
                "young": {"members": ["a", "b"], "is_married": {y: True}},
            },
            "households": {"o": {"members": list(p), "rent": {y: 6_000}, "council_tax": {y: 1_500}, "tenure_type": {y: "RENT_FROM_COUNCIL"}}},
        }
    )


def test_a_claim_rules_out_only_that_couples_election():
    tax = "income_tax_before_winter_fuel_payment_charge"
    # Without the claim she elects: 7,430 x 20% - 252. With it: 1,486 - 1,170.
    # The others: 17,430 x 20% - 252 either way.
    for claims, first in ((False, 1_234), (True, 316)):
        s = two_couples(claims)
        assert s.calculate("makes_marriage_allowance_election", 2026).tolist() == [False, not claims, True, False]
        assert s.calculate(tax, 2026).tolist() == pytest.approx([first, 0, 0, 3_234], abs=0.01)
        assert np.isfinite(s.calculate("household_net_income", 2026)).all()
        for name in ("pension_credit", "housing_benefit", "pension_credit_employment_income_tax", "council_tax_reduction"):
            s.calculate(name, 2026)
