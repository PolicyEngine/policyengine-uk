"""Guarantee Credit follows the income's real distance from the guarantee.

A guarantee credit of any size passports a family to all of its rent and
council tax, so the sign of a shortfall of a fraction of a penny matters. State
Pension Credit Act 2002 s. 2: the claimant qualifies where income "does not
exceed" the guarantee, and gets the difference. SPC Regs 2002 reg. 24A resolves
a fraction of a penny to the claimant's advantage.

The expected amounts are worked out here in exact fractions of a pound.
"""

import random
from fractions import Fraction

import numpy as np
import pytest
from policyengine_core.model_api import YEAR, Variable
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation
from policyengine_uk.entities import BenUnit

REGIONS = ("NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
PERSONAL_ALLOWANCE = 12_570
CLASS_3 = 907.40


def pounds(pence):
    return Fraction(pence, 100)


def simulate(families, year):
    """Each family is (people, family inputs, household inputs)."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, (people, family, home) in enumerate(families):
        members = [f"person_{i}_{j}" for j in range(len(people))]
        for name, inputs in zip(members, people):
            situation["people"][name] = {
                variable: {year: value} for variable, value in inputs.items()
            }
        situation["benunits"][f"family_{i}"] = {
            "members": members,
            "would_claim_pc": {year: True},
            "would_claim_uc": {year: False},
            **{variable: {year: value} for variable, value in family.items()},
        }
        situation["households"][f"home_{i}"] = {
            "members": members,
            "savings": {year: 0},
            "region": {year: REGIONS[i % len(REGIONS)]},
            **{variable: {year: value} for variable, value in home.items()},
        }
    return Simulation(situation=situation)


def check(simulation, year, shortfalls, settled=0):
    """Compare the award with exact shortfalls. A family whose shortfall is
    nil or more than ``settled`` pounds must fall on the right side."""
    credit = simulation.calculate("guarantee_credit", year)
    eligible = simulation.calculate("is_guarantee_credit_eligible", year)
    receipt = simulation.calculate("in_receipt_of_guarantee_credit", year)
    clear = np.array([s == 0 or abs(s) > settled for s in shortfalls])
    positive = np.array([s > 0 for s in shortfalls])
    at_or_below = np.array([s >= 0 for s in shortfalls])
    # The draws must reach both sides of the guarantee and the guarantee.
    assert (positive & clear).sum() > 20
    assert (~at_or_below & clear).sum() > 20
    wrong = clear & (
        ((credit > 0) != positive)
        | (receipt != positive)
        | (np.asarray(eligible) != at_or_below)
    )
    assert not wrong.any(), [
        (int(i), float(shortfalls[i]), float(credit[i])) for i in np.flatnonzero(wrong)
    ][:10]
    expected = np.array([float(max(s, 0)) for s in shortfalls])
    assert np.abs(credit - expected).max() <= 0.001


# Year: couple's weekly guarantee, notional Class 2 for the year (3.45 a week,
# ended on 6 April 2024) and the Class 4 main rate.
TRADERS = {
    2023: (Fraction("306.85"), Fraction("179.40"), Fraction("0.09")),
    2024: (Fraction("332.95"), Fraction(0), Fraction("0.06")),
    2025: (Fraction("346.60"), Fraction(0), Fraction("0.06")),
}


def trader_income(profit, pension, year):
    """Income of a couple with 20,000 of savings, one of whom trades."""
    _, class_2, class_4 = TRADERS[year]
    notional = (Fraction("0.20") + class_4) * (profit - PERSONAL_ALLOWANCE) + class_2
    tariff = 20 * 52
    disregard = 10 * 52
    return profit + pension + tariff - notional - disregard


def trading_couple(profit, pension, class_3):
    """A mixed-age couple that keeps Pension Credit under SI 2019/37 art. 4."""
    claimant = {
        "age": 75,
        "state_pension": float(pension),
        "pension_credit_reported": 100,
        "would_claim_marriage_allowance": False,
    }
    trader = {
        "age": 62,
        "self_employment_income": float(profit),
        "would_claim_marriage_allowance": False,
        "ni_class_3": CLASS_3 if class_3 else 0,
    }
    home = {
        "savings": 20_000,
        "tenure_type": "RENT_FROM_COUNCIL",
        "rent": 7_800,
        "council_tax": 2_000,
        "region": "WALES",
    }
    return [claimant, trader], {"claims_all_entitled_benefits": True}, home


@pytest.mark.parametrize("year2", [0, 1, 2, 3])
def test_measure(year2):
    """These come from 32-bit incomes. A shortfall of nothing gives no credit,
    and one of more than a tenth of a penny a year gives one."""
    year = 2025
    guarantee = Fraction("346.60") * 52
    draw = random.Random(100 + year2)
    families, shortfalls = [], []
    for i in range(1_200):
        # A partner's taxed pension, or a partner's wage under pension age.
        amount = Fraction(draw.randrange(13_000, 17_000))
        if draw.random() < 0.7:
            amount += pounds(draw.randrange(100))
        taxed_pension = i % 2 == 0
        charge = Fraction("0.20") * (amount - PERSONAL_ALLOWANCE)
        if not taxed_pension:
            # Class 1 at 8% over 241.73 a week. 10 a week of pay is disregarded.
            charge += Fraction("0.08") * (amount - Fraction("241.73") * 52) + 520
        gap = guarantee - (amount - charge)
        pension = pounds(int(gap * 100) + draw.choice((-1, 0, 1)))
        source = "private_pension_income" if taxed_pension else "employment_income"
        people = [
            {
                "age": 75,
                "state_pension": float(pension),
                "pension_credit_reported": 100,
                "would_claim_marriage_allowance": False,
            },
            {
                "age": 75 if taxed_pension else 64,
                source: float(amount),
                "would_claim_marriage_allowance": False,
            },
        ]
        families.append((people, {}, {"region": "NORTH_WEST"}))
        shortfalls.append(gap - pension)
    simulation = simulate(families, year)
    from policyengine_uk.variables.gov.dwp.pension_credit.pension_credit_income import (
        assessed_income,
    )
    from policyengine_core.periods import period as P

    income, known = assessed_income(
        simulation.populations["benunit"],
        P(year),
        simulation.tax_benefit_system.parameters,
    )
    error = income - np.array([float((guarantee - s) * 100) for s in shortfalls])
    even, odd = np.abs(error[::2]), np.abs(error[1::2])
    assert False, (
        "MEASURE",
        even.max(),
        odd.max(),
        np.percentile(even, 99),
        np.percentile(odd, 99),
        int(known.sum()),
    )
