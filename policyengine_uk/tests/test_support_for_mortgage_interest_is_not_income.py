"""A Support for Mortgage Interest loan is a debt, so no measure of household
income, benefits or government spending counts it."""

import pytest

from policyengine_uk import Simulation

YEAR = 2026
MEASURES = [
    "universal_credit",
    "household_market_income",
    "household_benefits",
    "household_net_income",
    "hbai_household_net_income",
    "gov_spending",
    "gov_balance",
]


def homeowner(loan_capital):
    return Simulation(
        situation={
            "people": {"claimant": {"age": {YEAR: 40}}},
            "benunits": {
                "claimant_family": {
                    "members": ["claimant"],
                    "would_claim_uc": {YEAR: True},
                    "support_for_mortgage_interest_loan_capital": {YEAR: loan_capital},
                }
            },
            "households": {
                "household": {
                    "members": ["claimant"],
                    "tenure_type": {YEAR: "OWNED_WITH_MORTGAGE"},
                }
            },
        }
    )


def test_the_loan_changes_no_income_or_spending():
    without, with_loan = homeowner(0), homeowner(200_000)
    loan = "support_for_mortgage_interest_loan"
    assert without.calculate(loan, YEAR).item() == 0
    # 3.66% x £200,000.
    assert with_loan.calculate(loan, YEAR).item() == pytest.approx(7_320, abs=0.01)
    for measure in MEASURES:
        assert (
            with_loan.calculate(measure, YEAR).item()
            == without.calculate(measure, YEAR).item()
        ), measure
