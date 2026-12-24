"""Means tests that disregard a discretionary trust payment.

These tests leave the payment out and take off no tax on it (SPC Regs 2002
Sch. IV para. 11; HB Regs 2006 Sch. 5 paras 1 and 14; SI 2012/2885 Sch. 5 para.
12). The payment is taxed as the top slice of the person's income other than
savings and dividends. So for people with no savings or dividends, and with
income below the £100,000 at which the Personal Allowance falls, adding a
payment must leave every one of these amounts where it was.
"""

from itertools import product

import numpy as np
import pytest

from policyengine_uk import Simulation

PENSIONS = (0, 3_000, 12_000, 20_000)
PAY = ((0, None), (250, None), (15_000, None), (15_000, 1_000))
PROFITS = (0, 2_000)
RENTS = (0, 9_500)
# Income of 10,000 and 40,000 with the tax credit.
PAYMENTS = (5_500, 22_000)
# Country, local authority and age.
PLACES = (
    ("ENGLAND", "MAIDSTONE", 75),
    ("SCOTLAND", "GLASGOW_CITY", 75),
    ("WALES", "CARDIFF", 75),
    ("ENGLAND", "MAIDSTONE", 40),
    ("ENGLAND", "NEWHAM", 40),
    ("SCOTLAND", "GLASGOW_CITY", 40),
    ("WALES", "CARDIFF", 40),
)
UNMOVED = (
    "legacy_means_test_deducted_income_tax",
    "rent_a_room_income_tax_after_reductions",
    "pension_credit_employment_income_tax",
    "pension_credit_self_employment_income_tax",
    "pension_credit_income",
    "housing_benefit_net_earnings",
    "housing_benefit_applicable_income",
    "income_support_net_earnings",
    "income_support_applicable_income",
    "council_tax_reduction_net_earnings",
    "council_tax_reduction_tax_deduction",
    "council_tax_reduction_applicable_income",
)


def simulate(households, year, paid):
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (pension, (pay, withheld), profit, rent, payment, place) in enumerate(
        households
    ):
        country, area, age = place
        owner = {
            "age": age,
            "is_household_head": True,
            "private_pension_income": pension,
            "employment_income": pay,
            "self_employment_income": profit,
            "discretionary_trust_payments": payment if paid else 0,
        }
        if withheld is not None:
            owner["employment_income_tax_paid"] = withheld
        people = {f"owner{i}": owner}
        if rent:
            people[f"lodger{i}"] = {
                "age": 30,
                "is_household_head": False,
                "rent_paid_as_lodger": rent,
            }
        for name, inputs in people.items():
            situation["people"][name] = {k: {year: v} for k, v in inputs.items()}
            situation["benunits"][f"unit_{name}"] = {
                "members": [name],
                "would_claim_uc": {year: False},
                "would_claim_pc": {year: False},
            }
        situation["households"][f"home{i}"] = {
            "members": list(people),
            "country": {year: country},
            "local_authority": {year: area},
            "council_tax": {year: 2_000},
            "savings": {year: 0},
        }
    return Simulation(situation=situation)


# From 2027-28 rent has its own rates outside Scotland.
@pytest.mark.parametrize(
    "place, year", [(place, 2026) for place in PLACES] + [(PLACES[0], 2027)]
)
def test_the_payment_moves_no_test_that_disregards_it(place, year):
    households = [
        (*case, place) for case in product(PENSIONS, PAY, PROFITS, RENTS, PAYMENTS)
    ]
    with_payment = simulate(households, year, True)
    without = simulate(households, year, False)
    raised = with_payment.calculate("income_tax", year) - without.calculate(
        "income_tax", year
    )
    assert (np.asarray(raised) > 1).sum() > len(households) / 2
    for variable in UNMOVED:
        np.testing.assert_allclose(
            np.asarray(with_payment.calculate(variable, year)),
            np.asarray(without.calculate(variable, year)),
            atol=0.05,
            err_msg=variable,
        )
