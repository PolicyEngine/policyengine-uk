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


def couple_with(year, wife, husband=None, **family):
    """A husband of 92 with a pension of 30,000 and a wife of 73, claiming."""
    people = {
        "husband": {"age": 92, "gender": "MALE", "private_pension_income": 30_000},
        "wife": {"age": 73, "gender": "FEMALE"} | wife,
    }
    people["husband"] |= husband or {}
    for person in people.values():
        person["is_claimant_or_partner"] = True
    family = {
        "is_married": True,
        "claims_married_couples_allowance": True,
        "married_couples_allowance_goes_to_husband": False,
    } | family
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in people.items()
            },
            "benunits": {
                "couple": {"members": list(people)}
                | {key: {year: value} for key, value in family.items()}
            },
            "households": {"home": {"members": list(people)}},
        }
    )


CLAIM = "married_couples_allowance_from_claim"


@pytest.mark.parametrize(
    "contribution, trading, pension, recipient",
    [
        # Pay of 70,000.02 less expenses of 1,000.05 is 68,999.97, the most that
        # can be relieved (FA 2004 s. 190). Net income: 30,000 for each at the
        # limit and above it, and a penny more for her below it.
        (68_999.96, 0, 30_000, "wife"),
        (68_999.97, 0, 30_000, None),
        (68_999.98, 0, 30_000, None),
        (68_999.99, 0, 30_000, None),
        (75_000, 0, 30_000, None),
        # Profits count as earnings too, so more is relieved. The trading
        # allowance covers profits only up to 1,000, so with 1,000.01 the limit
        # is 69,999.98.
        (69_999.97, 1_000.01, 30_000, "wife"),
        (69_999.98, 1_000.01, 30_000, None),
        (69_999.99, 1_000.01, 30_000, None),
        # With 1,500 she has 70,499.97 - 69,999.98 = 499.99 more.
        (69_999.98, 1_500, 29_500.01, None),
        (69_999.98, 1_500, 29_500.02, "wife"),
        (69_999.98, 1_500, 29_500, "husband"),
    ],
)
def test_a_contribution_above_earnings_is_relieved_up_to_earnings(
    contribution, trading, pension, recipient
):
    simulation = couple_with(
        2026,
        {
            "private_pension_income": pension,
            "employment_income": 70_000.02,
            "employment_expenses": 1_000.05,
            "employee_pension_contributions": contribution,
            "self_employment_income": trading,
        },
    )
    got = simulation.calculate(CLAIM, 2026)
    # 11,700, because neither income is above 39,200.
    expected = [11_700 if name == recipient else 0 for name in ("husband", "wife")]
    np.testing.assert_allclose(got, expected, atol=0.01)


@pytest.mark.parametrize(
    "pay, loss, his_pension, recipient",
    [
        # Pay less expenses of 1,000.05, so 48,999.97. The loss comes off as far
        # as there is income (ITA 2007 s. 25(4)).
        (50_000.02, 48_999.96, 0, "wife"),
        (50_000.02, 48_999.96, 0.01, None),
        (50_000.02, 48_999.97, 0, None),
        (50_000.02, 48_999.98, 0, None),
        (50_000.02, 48_999.98, 0.01, "husband"),
        # No more than 50,000 comes off (s. 24A): 61,000.05 - 1,000.05 - 50,000.
        (61_000.05, 50_000, 10_000, None),
        (61_000.05, 50_000.01, 10_000, None),
        (61_000.05, 49_999.99, 10_000, "wife"),
    ],
)
def test_a_trading_loss_next_to_its_limits(pay, loss, his_pension, recipient):
    simulation = couple_with(
        2026,
        {
            "employment_income": pay,
            "employment_expenses": 1_000.05,
            "trading_loss": loss,
        },
        {"private_pension_income": his_pension},
    )
    got = simulation.calculate(CLAIM, 2026)
    expected = [11_700 if name == recipient else 0 for name in ("husband", "wife")]
    np.testing.assert_allclose(got, expected, atol=0.01)


# Households whose stored amounts add up to a penny more or less than the
# amounts entered. Each has the wife's net income by hand.
ROUNDED = {
    # 77,293.23 - 68,883.06 + 6,134.03.
    "large expenses": (
        {
            "employment_income": 77_293.23,
            "employment_expenses": 68_883.06,
            "private_pension_income": 6_134.03,
        },
        14_544.20,
    ),
    # 122,275.67 - 114,152.30 + 8,737.44.
    "large capital allowances": (
        {
            "self_employment_income": 122_275.67,
            "capital_allowances": 114_152.30,
            "private_pension_income": 8_737.44,
        },
        16_860.81,
    ),
    # Receipts of 78,143.37 less the trading allowance of 1,000.
    "trading allowance on receipts": (
        {
            "self_employment_income": 77_802.81,
            "self_employment_gross_receipts": 78_143.37,
        },
        77_143.37,
    ),
    # All her pay after expenses, 103,421.71, goes into the pension.
    "net pay relief entered": (
        {
            "employment_income": 104_203.48,
            "employment_expenses": 781.77,
            "employee_pension_contributions": 103_421.71,
            "net_pay_pension_relief": 103_421.71,
            "private_pension_income": 22_807.52,
        },
        22_807.52,
    ),
    # Pay and profits, 74,725.28, go into the pension.
    "net pay relief entered beside profits": (
        {
            "employment_income": 73_324.91,
            "self_employment_income": 1_400.37,
            "employee_pension_contributions": 74_725.28,
            "net_pay_pension_relief": 73_324.91,
            "private_pension_income": 16_457.50,
        },
        16_457.50,
    ),
    # Income of 316,919.84. A loss comes off up to 25% of it, 79,229.96.
    "loss limited to 25%": (
        {
            "private_pension_income": 116_702.26,
            "employment_income": 119_701.75,
            "dividend_income": 80_515.83,
            "trading_loss": 130_000,
        },
        237_689.88,
    ),
}


@pytest.mark.parametrize("name", ROUNDED)
def test_rounding_in_storage_does_not_choose_the_spouse(name):
    """A penny either way decides who gets it, and equal incomes give nobody."""
    wife, net_income = ROUNDED[name]
    for penny, recipient in ((-1, "wife"), (0, None), (1, "husband")):
        # In two parts, so that each is stored to the penny.
        his = round(net_income * 100) + penny
        husband = {
            "private_pension_income": min(his, 13_000_000) / 100,
            "savings_interest_income": max(0, his - 13_000_000) / 100,
        }
        got = couple_with(2026, wife, husband).calculate(CLAIM, 2026)
        gets_it = [person == recipient for person in ("husband", "wife")]
        assert (got > 0).tolist() == gets_it, penny


def test_a_quarter_of_a_penny_is_more_income():
    """Her loss of 130,000 comes off up to 25% of 220,000.01, 55,000.0025. That
    leaves 165,000.0075, a quarter of a penny less than his 165,000.01."""
    simulation = couple_with(
        2026,
        {
            "private_pension_income": 110_000,
            "employment_income": 110_000.01,
            "trading_loss": 130_000,
        },
        {"private_pension_income": 100_000, "savings_interest_income": 65_000.01},
    )
    # 4,530, the least there is, because his income is far above 39,200.
    got = simulation.calculate(CLAIM, 2026)
    np.testing.assert_allclose(got, [4_530, 0], atol=0.01)


def test_drawn_contributions_near_earnings():
    """400 wives whose contribution is within two pence of their earnings, with
    and without profits and contributions relieved at source, in exact pence."""
    rng = np.random.default_rng(55)
    year = 2026
    people, benunits, households, expected = {}, {}, {}, []
    for number in range(400):
        pay = int(rng.integers(100_000, 9_000_000))
        expenses = int(rng.integers(0, 50_000)) * int(rng.integers(0, 2))
        # Above 1,000, so that the trading allowance does not cover them.
        profit = int(rng.integers(100_001, 300_000)) * int(rng.integers(0, 2))
        at_source = int(rng.integers(0, 200_000)) * int(rng.integers(0, 2))
        earnings = pay - expenses + profit
        contribution = max(0, earnings + int(rng.integers(-2, 3)))
        relieved = min(contribution, earnings)
        hers = 3_000_000
        his = hers + int(rng.integers(-1, 2))
        entries = {
            "employment_income": pay,
            "employment_expenses": expenses,
            "self_employment_income": profit,
            "employee_pension_contributions": contribution,
            "personal_pension_contributions": at_source,
            "private_pension_income": hers - (earnings - relieved),
        }
        members = [f"husband_{number}", f"wife_{number}"]
        people[members[0]] = {
            "age": {year: 92},
            "gender": {year: "MALE"},
            "private_pension_income": {year: his / 100},
        }
        people[members[1]] = {"age": {year: 73}, "gender": {year: "FEMALE"}} | {
            name: {year: pence / 100} for name, pence in entries.items()
        }
        for name in members:
            people[name]["is_claimant_or_partner"] = {year: True}
        benunits[f"couple_{number}"] = {
            "members": members,
            "is_married": {year: True},
            "claims_married_couples_allowance": {year: True},
            "married_couples_allowance_goes_to_husband": {year: False},
        }
        households[f"home_{number}"] = {"members": members}
        expected += [his > hers, hers > his]
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    got = simulation.calculate(CLAIM, year) > 0
    np.testing.assert_array_equal(got, expected)


@pytest.mark.parametrize(
    "name, person, amount",
    [
        ("makes_marriage_allowance_election", "wife", True),
        ("marriage_allowance_relinquished", "wife", 1_260),
        ("marriage_allowance", "husband", 1_260),
        ("marriage_allowance_tax_reduction", "husband", 252),
    ],
)
@pytest.mark.parametrize("older_rules", [True, False])
def test_a_claim_beside_an_entered_marriage_allowance_is_refused(
    name, person, amount, older_rules
):
    """ITA 2007 s. 55B(2)(d): no Marriage Allowance for a couple that claims
    Married Couple's Allowance."""
    entered = {name: amount}
    # Building the simulation can already work out the allowance.
    with pytest.raises(ValueError, match=f"claims_married_couples_allowance.*{name}"):
        couple_with(
            2026,
            entered if person == "wife" else {},
            entered if person == "husband" else {},
            married_couples_allowance_goes_to_husband=older_rules,
        ).calculate("income_tax", 2026)


@pytest.mark.parametrize("his_pension", [12_800, 12_150, 12_100])
def test_a_claim_leaves_the_low_earners_pension_payment_alone(his_pension):
    """FA 2004 s. 193A(2)(b): the tax that her contributions save is at least
    what they save without Married Couple's Allowance. Without them she has the
    higher income, 13,500, and so the allowance. With them she has 12,150, and
    the allowance is his, nobody's or hers. Each time the payment is
    1,350 x 20% - (13,500 - 12,570) x 20% = 84."""
    simulation = couple_with(
        2026,
        {"employment_income": 13_500, "employee_pension_contributions": 1_350},
        {"private_pension_income": his_pension},
    )
    got = simulation.calculate("low_earners_pension_payment", 2026)
    np.testing.assert_allclose(got, [0, 84], atol=0.01)


def test_entries_of_no_marriage_allowance_stand_beside_a_claim():
    """His tax: (30,000 - 12,570) x 20% - 1,170 = 2,316."""
    simulation = couple_with(
        2026,
        {"makes_marriage_allowance_election": False, "marriage_allowance": 0},
        married_couples_allowance_goes_to_husband=True,
    )
    assert simulation.calculate("income_tax", 2026)[0] == pytest.approx(2_316, abs=0.01)
    # Without a claim an entered election still stands: 3,486 - 252.
    simulation = couple_with(
        2026,
        {"makes_marriage_allowance_election": True},
        claims_married_couples_allowance=False,
    )
    assert simulation.calculate("income_tax", 2026)[0] == pytest.approx(3_234, abs=0.01)
