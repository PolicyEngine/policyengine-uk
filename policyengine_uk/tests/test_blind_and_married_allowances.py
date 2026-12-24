"""Blind Person's Allowance and Married Couple's Allowance (ITA 2007 ss. 38 and
43 to 46): one family's claim beside another's entered amounts, and the amounts
projected for years the Act does not yet give.

The YAML cases in tests/policy cover who gets each allowance.
"""

import math
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.parameters.gov.economic_assumptions.create_economic_assumption_indices import (
    growth_horizon,
)
from policyengine_uk.parameters.gov.hmrc.create_threshold_indexation import (
    index_basic_rate_limit,
    index_personal_allowance,
)


def two_couples(entered, claims):
    """Two couples of 92 and 88. The first husband has the amounts ``entered``.
    The second husband is blind and, if ``claims``, claims both allowances."""
    years = (2026, 2027)

    def every_year(value):
        return {year: value for year in years}

    people, benunits, households = {}, {}, {}
    for couple in ("entered", "claiming"):
        members = [f"{couple}_husband", f"{couple}_wife"]
        for name, age, gender, pension in (
            (members[0], 92, "MALE", 30_000),
            (members[1], 88, "FEMALE", 34_000),
        ):
            people[name] = {
                "age": every_year(age),
                "gender": every_year(gender),
                "private_pension_income": every_year(pension),
            }
        benunits[couple] = {"members": members, "is_married": every_year(True)}
        households[couple] = {"members": members}
    people["entered_husband"] |= entered
    people["claiming_husband"]["is_blind"] = every_year(True)
    if claims:
        people["claiming_husband"]["claims_blind_persons_allowance"] = every_year(True)
        benunits["claiming"]["claims_married_couples_allowance"] = every_year(True)
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


@pytest.mark.parametrize("period", ["2025", "2026", "year:2025:2", "year:2026:2"])
def test_a_claim_and_an_entered_amount_leave_each_other_alone(period):
    """Entered: (30,000 - 12,570 - 2,000) x 20% - 10% x 4,360 = 2,650. Claiming:
    (30,000 - 12,570 - 3,250) x 20% - 10% x 11,700 = 1,666."""
    entered = {
        "blind_persons_allowance": {period: 2_000},
        "married_couples_allowance": {period: 4_360},
    }
    alone = two_couples(entered, claims=False)
    beside = two_couples(entered, claims=True)
    np.testing.assert_allclose(
        alone.calculate("income_tax", 2026)[[0, 2]], [2_650, 3_486], atol=0.01
    )
    np.testing.assert_allclose(
        beside.calculate("income_tax", 2026)[[0, 2]], [2_650, 1_666], atol=0.01
    )
    # The entered amounts carry forward to the next year as they do without
    # the claim.
    for name in ("blind_persons_allowance", "married_couples_allowance"):
        np.testing.assert_array_equal(
            beside.calculate(name, 2027), alone.calculate(name, 2027)
        )


def test_nothing_changes_without_a_claim():
    simulation = two_couples({}, claims=False)
    for name in (
        "blind_persons_allowance",
        "blind_persons_allowance_from_claim",
        "married_couples_allowance",
        "married_couples_allowance_from_claim",
    ):
        assert not simulation.calculate(name, 2026).any()


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def amounts(root):
    allowances = root.hmrc.income_tax.allowances
    married = allowances.married_couples_allowance
    return {
        "blind": allowances.blind_persons_allowance.amount,
        "maximum": married.maximum,
        "minimum": married.minimum,
        "limit": married.income_limit,
    }


def test_projected_amounts_round_every_year(system):
    """ITA 2007 s. 57(3) rounds each year's increase up to 10 pounds, and
    s. 57(4) rounds each year's income limit up to 100, from the year before.
    Written here in exact fractions, without the model's own steps."""
    growth = system.parameters.gov.economic_assumptions.yoy_growth
    parameters = amounts(system.parameters.gov)
    held = {name: Fraction(int(leaf("2026"))) for name, leaf in parameters.items()}
    assert held == {
        "blind": 3_250,
        "maximum": 11_700,
        "minimum": 4_530,
        "limit": 39_200,
    }
    for year in range(2027, growth_horizon(growth) + 1):
        rise = Fraction(repr(float(growth.september_cpi_uprating(f"{year}-01-01"))))
        for name, previous in held.items():
            if rise <= 0:
                continue
            if name == "limit":
                held[name] = Fraction(100 * math.ceil(previous * (1 + rise) / 100))
            else:
                held[name] = previous + 10 * math.ceil(previous * rise / 10)
        got = {name: leaf(str(year)) for name, leaf in parameters.items()}
        assert got == pytest.approx({k: float(v) for k, v in held.items()}), year


def test_two_increases_in_a_row_by_hand():
    # 3,250 x 3.5% = 113.75, so 120. 3,370 x 3.4% = 114.58, so 120 again.
    first = index_personal_allowance(Decimal(3_250), Decimal("0.035"))
    assert first == 3_370
    assert index_personal_allowance(first, Decimal("0.034")) == 3_490
    # 39,200 x 1.035 = 40,572, so 40,600. 40,600 x 1.034 = 41,980.40, so 42,000.
    first = index_basic_rate_limit(Decimal(39_200), Decimal("0.035"))
    assert first == 40_600
    assert index_basic_rate_limit(first, Decimal("0.034")) == 42_000


def test_a_change_to_one_year_moves_the_years_after_it():
    """Section 57 starts each year from the amount for the year before."""
    path = "gov.hmrc.income_tax.allowances.blind_persons_allowance.amount"
    simulation = Simulation(
        situation={"people": {"person": {"age": {2028: 40}}}},
        reform={path: {"2028-01-01.2028-12-31": 5_000}},
    )
    gov = simulation.tax_benefit_system.parameters.gov
    amount = amounts(gov)["blind"]
    assert amount("2028") == 5_000
    rise = gov.economic_assumptions.yoy_growth.september_cpi_uprating
    increase = Fraction(repr(float(rise("2029-01-01"))))
    assert amount("2029") == 5_000 + 10 * math.ceil(5_000 * increase / 10)
