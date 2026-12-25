"""Blind Person's Allowance and Married Couple's Allowance (ITA 2007 ss. 38 and
43 to 46): one family's claim beside what another enters, the incomes that
decide who gets the second, and the amounts projected for years the Act does not
yet give.

The YAML cases in tests/policy cover who gets each allowance.
"""

import math
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.data.economic_assumptions import PROJECTION_END_YEAR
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


YEARS = (2025, 2026, 2027)


def families(claims):
    """Married couples in homes of their own. Each husband is 92 and blind with
    30,000 of pension, each wife 88 with 34,000. ``claims`` gives, for each
    couple, the years it enters each input for."""
    people, benunits, households = {}, {}, {}
    for couple, entered in enumerate(claims):
        members = [f"husband_{couple}", f"wife_{couple}"]
        for name, age, gender, pension in (
            (members[0], 92, "MALE", 30_000),
            (members[1], 88, "FEMALE", 34_000),
        ):
            people[name] = {
                "age": dict.fromkeys(YEARS, age),
                "gender": dict.fromkeys(YEARS, gender),
                "private_pension_income": dict.fromkeys(YEARS, pension),
            }
        people[members[0]]["is_blind"] = dict.fromkeys(YEARS, True)
        benunits[f"couple_{couple}"] = {
            "members": members,
            "is_married": dict.fromkeys(YEARS, True),
        }
        households[f"home_{couple}"] = {"members": members}
        for name, values in entered.items():
            target = (
                people[members[0]]
                if name == "claims_blind_persons_allowance"
                else benunits[f"couple_{couple}"]
            )
            target[name] = values
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )


def claimed_in(*years, husband=True):
    entered = {
        "claims_blind_persons_allowance": dict.fromkeys(years, True),
        "claims_married_couples_allowance": dict.fromkeys(years, True),
    }
    if not husband:
        entered["married_couples_allowance_goes_to_husband"] = dict.fromkeys(
            years, False
        )
    return entered


CLAIMS = {
    "none": {},
    "2025": claimed_in(2025),
    "2026": claimed_in(2026),
    "every year": claimed_in(*YEARS),
    "2025, newer rules": claimed_in(2025, husband=False),
    "newer rules entered for 2025 only": {
        **claimed_in(*YEARS),
        "married_couples_allowance_goes_to_husband": {2025: False},
    },
}


@pytest.mark.parametrize("other", CLAIMS)
@pytest.mark.parametrize("first", CLAIMS)
def test_a_family_does_not_depend_on_the_years_another_claims_for(first, other):
    alone = families([CLAIMS[first]])
    beside = families([CLAIMS[first], CLAIMS[other]])
    for year in YEARS:
        for name in ("claims_blind_persons_allowance", "income_tax"):
            np.testing.assert_array_equal(
                beside.calculate(name, year)[:2], alone.calculate(name, year), str(year)
            )


def test_a_claim_counts_only_for_the_years_it_is_entered_for():
    """2025-26: (30,000 - 12,570 - 3,130) x 20% - 10% x 11,270 = 1,733 with both
    claims. 2026-27: (30,000 - 12,570) x 20% = 3,486 with no claim, and
    3,486 - 20% x 3,250 - 10% x 11,700 = 1,666 with both."""
    alone = families([claimed_in(2025)])
    for year, tax in ((2025, 1_733), (2026, 3_486), (2027, 3_486)):
        assert alone.calculate("income_tax", year)[0] == pytest.approx(tax, abs=0.01)
    simulation = families([claimed_in(2025), claimed_in(2026)])
    np.testing.assert_allclose(
        simulation.calculate("income_tax", 2026)[[0, 2]], [3_486, 1_666], atol=0.01
    )
    # A claim withdrawn, or made, in a later step.
    simulation.set_input("claims_blind_persons_allowance", 2026, [True, False] * 2)
    simulation.set_input("claims_married_couples_allowance", 2026, [True, False])
    np.testing.assert_allclose(
        simulation.calculate("income_tax", 2026)[[0, 2]], [1_666, 2_836], atol=0.01
    )


@pytest.mark.parametrize("period", ["year:2025:2", "2026-04"])
@pytest.mark.parametrize(
    "name",
    [
        "claims_blind_persons_allowance",
        "claims_married_couples_allowance",
        "married_couples_allowance_goes_to_husband",
    ],
)
def test_an_entry_for_anything_but_one_year_is_refused(name, period):
    entered = {**claimed_in(2026), name: {period: True}}
    with pytest.raises(Exception, match=name):
        families([entered]).calculate("income_tax", 2026)


def test_a_dataset_carries_its_claims_into_each_later_year():
    ids = np.array([1, 2])
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": 1,
                "person_household_id": 1,
                "age": 92.0,
                "gender": ["MALE", "FEMALE"],
                "is_blind": [True, False],
                "claims_blind_persons_allowance": [True, False],
            }
        ),
        benunit=pd.DataFrame(
            {"benunit_id": [1], "claims_married_couples_allowance": [True]}
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": 1.0,
                "region": "LONDON",
                "tenure_type": "OWNED_OUTRIGHT",
                "rent": 0.0,
                "council_tax": 0.0,
            }
        ),
        fiscal_year=2026,
    )
    simulation = Simulation(dataset=dataset)
    for year in (2026, 2028):
        assert simulation.calculate("claims_blind_persons_allowance", year)[0]
        assert simulation.calculate("claims_married_couples_allowance", year)[0]
    after = PROJECTION_END_YEAR + 1
    assert not simulation.calculate("claims_blind_persons_allowance", after).any()
    assert not simulation.calculate("claims_married_couples_allowance", after).any()


def drawn_spouse(rng, net_income, can_contribute):
    """Entries, in pence, that come to ``net_income``, and the amount that
    s. 58 takes off it."""

    def draw(most):
        return int(rng.integers(0, 100 * most)) * int(rng.integers(0, 2))

    entries = {
        "charitable_investment_gifts": draw(20_000),
        "other_deductions": draw(5_000),
        "trading_loss": draw(20_000),
        "employment_expenses": draw(3_000),
        "gift_aid": draw(4_000),
    }
    at_source = 0
    if can_contribute:
        entries["employee_pension_contributions"] = draw(9_000)
        at_source = entries["personal_pension_contributions"] = draw(9_000)
    left = net_income + sum(
        amount
        for name, amount in entries.items()
        if name not in ("gift_aid", "personal_pension_contributions")
    )
    # Pay that covers the expenses and the contributions.
    entries["employment_income"] = 2_100_000 + draw(5_000)
    left -= entries["employment_income"]
    for name in ("savings_interest_income", "dividend_income"):
        entries[name] = int(left * rng.random() / 2) * int(rng.integers(0, 2))
        left -= entries[name]
    entries["private_pension_income"] = left
    assert min(entries.values()) >= 0
    return entries, Fraction(entries["gift_aid"] * 5, 4) + at_source


@pytest.mark.parametrize("year", [2018, 2026])
def test_the_right_spouse_and_amount_to_the_penny(year, system):
    """Couples whose net incomes are equal, or a penny apart, made up of many
    entries in pence, against ss. 45, 46 and 58 in exact fractions."""
    rng = np.random.default_rng(264)
    p = system.parameters(str(year)).gov.hmrc.income_tax.allowances
    p = p.married_couples_allowance
    people, benunits, households, expected = {}, {}, {}, []
    for couple in range(400):
        # Above 131,072 pounds, stored amounts can be a penny or two out, so
        # there the incomes are equal or a pound apart.
        large = couple % 4 == 0
        his = int(rng.integers(13_200_000, 40_000_000) if large else 0) or int(
            rng.integers(3_000_000, 9_000_000)
        )
        hers = his + int(rng.integers(-1, 2)) * (100 if large else 1)
        older_rules = bool(rng.integers(0, 2))
        members = [f"husband_{couple}", f"wife_{couple}"]
        amounts = []
        for name, age, gender, income in (
            (members[0], 92, "MALE", his),
            (members[1], 73, "FEMALE", hers),
        ):
            entries, taken_off = drawn_spouse(rng, income, can_contribute=age < 75)
            people[name] = {"age": {year: age}, "gender": {year: gender}} | {
                variable: {year: pence / 100} for variable, pence in entries.items()
            }
            excess = max(0, (income - taken_off) / 100 - Fraction(p.income_limit))
            amounts.append(max(p.maximum - excess / 2, Fraction(p.minimum)))
        gets = (True, False) if older_rules else (his > hers, hers > his)
        expected += [float(a) if get else 0 for a, get in zip(amounts, gets)]
        benunits[f"couple_{couple}"] = {
            "members": members,
            "is_married": {year: True},
            "claims_married_couples_allowance": {year: True},
            "married_couples_allowance_goes_to_husband": {year: older_rules},
        }
        households[f"home_{couple}"] = {"members": members}
    for name in people:
        people[name]["is_claimant_or_partner"] = {year: True}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    got = simulation.calculate("married_couples_allowance_from_claim", year)
    np.testing.assert_allclose(got, expected, atol=0.01)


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
