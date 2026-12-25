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
from policyengine_uk.entities import BenUnit, Person

REGIONS = ("NORTH_WEST", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
PERSONAL_ALLOWANCE = 12_570
CLASS_3 = 907.40


def pounds(pence):
    return Fraction(pence, 100)


def simulate(families, year, reform=None):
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
    return Simulation(situation=situation, reform=reform)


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
    assert np.abs(credit - expected).max() <= max(0.001, settled)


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


@pytest.mark.parametrize(
    "profit, pension, shortfall",
    [
        # 12,603.40 + 3,021.88 + 1,040 - (179.40 + 29% x 33.40) - 520 =
        # 15,956.194, against 306.85 x 52 = 15,956.20.
        ("12603.40", "3021.88", "0.006"),
        # 12,600.05 + 3,024.26 + 1,040 - (179.40 + 29% x 30.05) - 520 =
        # 15,956.1955. The shortfall is under half a penny, but it is real.
        ("12600.05", "3024.26", "0.0045"),
        # A penny more pension: 15,956.2055.
        ("12600.05", "3024.27", "-0.0055"),
        # 13,310.86 + 2,519.59 + 1,040 - (179.40 + 29% x 740.86) - 520 =
        # 15,956.2006, and a penny less pension.
        ("13310.86", "2519.59", "-0.0006"),
        ("13310.86", "2519.58", "0.0094"),
        # 12,970 + 2,762 + 1,040 - (179.40 + 29% x 400) - 520 = 15,956.60, and
        # 40 pence less pension, which is the guarantee.
        ("12970", "2762", "-0.40"),
        ("12970", "2761.60", "0"),
    ],
)
def test_linked_awards_follow_the_real_shortfall(profit, pension, shortfall):
    year = 2023
    profit, pension, shortfall = map(Fraction, (profit, pension, shortfall))
    assert Fraction("306.85") * 52 - trader_income(profit, pension, year) == shortfall
    simulation = simulate(
        [trading_couple(profit, pension, class_3) for class_3 in (False, True)], year
    )
    award = float(max(shortfall, 0))
    np.testing.assert_allclose(
        simulation.calculate("guarantee_credit", year), award, rtol=1e-5, atol=0
    )
    paid = shortfall > 0
    for variable, amount in (
        ("in_receipt_of_guarantee_credit", 1),
        ("housing_benefit", 7_800),
        ("simulated_council_tax_reduction_benunit", 2_000),
    ):
        result = simulation.calculate(variable, year)
        if paid:
            np.testing.assert_allclose(result, amount, atol=0.01, err_msg=variable)
        else:
            assert (result < amount).all(), variable


@pytest.mark.parametrize("year", sorted(TRADERS))
def test_traders_drawn_around_the_guarantee(year):
    """Profit and pension in whole pence, income within two pence of the
    guarantee. A third of the draws lie within 0.02 pence of a half penny."""
    draw = random.Random(year)
    weekly, _, class_4 = TRADERS[year]
    families, shortfalls = [], []
    while len(families) < 1_200:
        profit = pounds(draw.randrange(1_257_100, 1_500_000))
        gap = weekly * 52 - trader_income(profit, 0, year)
        fraction = gap * 100 % 1
        near_half = abs(fraction - Fraction(1, 2)) <= Fraction(2, 100)
        if len(families) % 3 == 0 and not near_half:
            continue
        if draw.random() < 0.1:
            # Some at the guarantee itself, where the profit allows it.
            profit = Fraction(draw.randrange(12_600, 15_000))
            gap = weekly * 52 - trader_income(profit, 0, year)
        pension = pounds(int(gap * 100) + draw.choice((-1, 0, 1, 2)))
        families.append(trading_couple(profit, pension, draw.random() < 0.5))
        shortfalls.append(gap - pension)
    assert shortfalls.count(0) > 5
    check(simulate(families, year), year, shortfalls)


def test_two_traders_with_income_equal_to_the_guarantee():
    """The tax payable on profit is taken out of the tax deduction again. That
    must leave nothing behind where two people pay some."""
    year = 2023
    draw = random.Random(1)
    families, shortfalls = [], []
    while len(families) < 200:
        profits = [pounds(draw.randrange(1_257_100, 1_330_000)) for _ in range(2)]
        # Two such profits are far over a couple's guarantee, so enter one
        # beside their income.
        notional = sum(
            Fraction("0.29") * (p - PERSONAL_ALLOWANCE) + Fraction("179.40")
            for p in profits
        )
        income = sum(profits) - notional - 520
        guarantee = pounds(int(income * 100) + draw.choice((0, 1)))
        people = [
            {
                "age": age,
                "self_employment_income": float(profit),
                "would_claim_marriage_allowance": False,
                "pension_credit_reported": 100,
            }
            for age, profit in zip((65, 62), profits)
        ]
        families.append((people, {"minimum_guarantee": float(guarantee)}, {}))
        shortfalls.append(guarantee - income)
    simulation = simulate(families, year)
    shortfall = simulation.calculate("guarantee_credit_shortfall", year)
    np.testing.assert_allclose(
        shortfall, np.array(shortfalls, dtype=float), rtol=1e-3, atol=1e-7
    )


def test_half_of_an_odd_penny_of_pension_contributions():
    """Half of a contribution of an odd number of pence is an exact half penny."""
    year = 2025
    guarantee = Fraction("227.10") * 52
    draw = random.Random(2)
    families, shortfalls = [], []
    for _ in range(400):
        contribution = pounds(draw.randrange(1, 200_000))
        gap = guarantee + contribution / 2
        pension = pounds(int(gap * 100) + draw.choice((-1, 0, 1)))
        person = {
            "age": 67,
            "state_pension": float(pension),
            "personal_pension_contributions": float(contribution),
        }
        families.append(([person], {}, {}))
        shortfalls.append(gap - pension)
    check(simulate(families, year), year, shortfalls)


def test_income_tax_and_class_1_leave_income_known_to_a_tenth_of_a_penny():
    """These come from 32-bit incomes. A shortfall of nothing gives no credit,
    and one of more than a tenth of a penny a year gives one."""
    year = 2025
    guarantee = Fraction("346.60") * 52
    draw = random.Random(3)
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
    assert shortfalls.count(0) > 5
    check(simulate(families, year), year, shortfalls, settled=Fraction("0.0015"))


@pytest.mark.parametrize(
    "income, expected",
    [(11_809.20, 0), (11_809.19, 0.01), (11_809.195, 0.005), (11_809.21, 0)],
)
def test_an_entered_income_is_used_as_entered(income, expected):
    """The person's own income is 5,000, well under the guarantee."""
    person = {"age": 67, "state_pension": 5_000}
    simulation = simulate([([person], {"pension_credit_income": income}, {})], 2025)
    credit = simulation.calculate("guarantee_credit", 2025)[0]
    assert credit == pytest.approx(expected, abs=0.0006)
    assert (credit > 0) == (expected > 0)
    eligible = simulation.calculate("is_guarantee_credit_eligible", 2025)[0]
    assert eligible == (income <= 11_809.20)


class flat_income(Reform):
    def apply(self):
        class pension_credit_income(Variable):
            value_type = float
            entity = BenUnit
            label = "Income for Pension Credit"
            definition_period = YEAR

            def formula(benunit, period, parameters):
                return benunit.filled_array(11_800.0)

        self.update_variable(pension_credit_income)


class no_income(Reform):
    def apply(self):
        self.neutralize_variable("pension_credit_income")


@pytest.mark.parametrize(
    # The guarantee is 11,809.20.
    "reform, credit",
    [(flat_income, 9.20), (no_income, 11_809.20)],
)
def test_a_reformed_income_is_used(reform, credit):
    person = {"age": {2025: 67}, "state_pension": {2025: 5_000}}
    simulation = Simulation(situation={"people": {"person": person}}, reform=reform)
    assert simulation.calculate("guarantee_credit", 2025)[0] == pytest.approx(
        credit, abs=0.001
    )


def linked_awards(families, year):
    simulation = simulate(families, year)
    return {
        variable: np.asarray(simulation.calculate(variable, year), dtype=float)
        for variable in (
            "guarantee_credit",
            "savings_credit",
            "housing_benefit",
            "council_tax_benefit",
        )
    }


@pytest.mark.parametrize(
    "deduction, credit",
    [
        # 14,000.69 + 2,029.81 + 1,040 - 594.30 - 520 = 15,956.20, which is
        # the guarantee. The model's own figure is 179.40 + 29% x 1,430.69 =
        # 594.3001.
        (594.30, 0),
        (594.31, 0.01),
        (594.29, 0),
        (None, 0.0001),
    ],
)
def test_an_entered_deduction_is_used_as_entered(deduction, credit):
    people, family, home = trading_couple(
        Fraction("14000.69"), Fraction("2029.81"), False
    )
    if deduction is not None:
        people[1]["pension_credit_self_employment_deductions"] = deduction
    awards = linked_awards([(people, family, home)], 2023)
    assert awards["guarantee_credit"][0] == pytest.approx(credit, abs=1e-5)
    assert (awards["guarantee_credit"][0] > 0) == (credit > 0)
    assert awards["housing_benefit"][0] == (7_800 if credit else 0)
    assert awards["council_tax_benefit"][0] == (2_000 if credit else 0)


class whole_pence_deduction(Reform):
    def apply(self):
        class pension_credit_self_employment_deductions(Variable):
            value_type = float
            entity = Person
            label = "Notional deductions"
            definition_period = YEAR

            def formula(person, period, parameters):
                return 594.30 * (person("self_employment_income", period) > 0)

        self.update_variable(pension_credit_self_employment_deductions)


def test_a_reformed_deduction_is_used():
    family = trading_couple(Fraction("14000.69"), Fraction("2029.81"), False)
    simulation = simulate([family], 2023, reform=whole_pence_deduction)
    assert simulation.calculate("guarantee_credit", 2023)[0] == 0
    assert simulation.calculate("housing_benefit", 2023)[0] == 0


# 60% x (332.95 - 301.22) x 52, and the income at which 40% of the excess over
# the guarantee of 17,313.40 uses it up: 17,313.40 + 2,474.94 = 19,788.34.
MOST_SAVINGS_CREDIT = Fraction("989.976")
SAVINGS_CREDIT_ENDS = Fraction("19788.34")


def savings_credit_couple(profit, state_pension, private_pension=3_000):
    """A mixed-age couple in 2024-25 with no savings, and its income."""
    people, family, home = trading_couple(profit, state_pension, False)
    people[0]["age"] = 80
    people[1]["private_pension_income"] = float(private_pension)
    home["savings"] = 0
    notional = Fraction("0.26") * (profit - PERSONAL_ALLOWANCE)
    income = profit + state_pension + private_pension - notional - 520
    return (people, family, home), income


@pytest.mark.parametrize(
    "state_pension, income, credit, housing_benefit",
    [
        # 40% x 0.0094 = 0.00376 below the end of Savings Credit. Housing
        # Benefit counts 19,788.33: 7,800 - 65% x (19,788.33 - applicable
        # amount) = 6,835.18.
        ("3679.99", "19788.3306", "0.00376", 6_835.18),
        # 0.0006 above it. The council works income out: 19,188.34.
        ("3680.00", "19788.3406", "0", 7_225.18),
        ("3680.01", "19788.3506", "0", 7_225.18),
    ],
)
def test_savings_credit_ends_where_the_taper_uses_it_up(
    state_pension, income, credit, housing_benefit
):
    family, worked_out = savings_credit_couple(
        Fraction("14000.19"), Fraction(state_pension)
    )
    assert worked_out == Fraction(income)
    awards = linked_awards([family], 2024)
    assert awards["guarantee_credit"][0] == 0
    assert awards["savings_credit"][0] == pytest.approx(
        float(Fraction(credit)), abs=1e-6
    )
    assert (awards["savings_credit"][0] > 0) == (Fraction(credit) > 0)
    assert awards["housing_benefit"][0] == pytest.approx(housing_benefit, abs=0.02)


def test_couples_drawn_around_the_end_of_savings_credit():
    draw = random.Random(4)
    families, credits = [], []
    while len(families) < 1_200:
        # Every 50th pound of profit leaves an income in whole pence.
        whole = draw.random() < 0.1
        profit = (
            Fraction(50 * draw.randrange(252, 300))
            if whole
            else pounds(draw.randrange(1_257_100, 1_500_000))
        )
        _, rest = savings_credit_couple(profit, Fraction(0))
        pension = pounds(
            int((SAVINGS_CREDIT_ENDS - rest) * 100) + draw.choice((-1, 0, 1))
        )
        family, income = savings_credit_couple(profit, pension)
        families.append(family)
        credits.append(
            max(
                MOST_SAVINGS_CREDIT - Fraction("0.4") * (income - Fraction("17313.40")),
                Fraction(0),
            )
        )
    awards = linked_awards(families, 2024)["savings_credit"]
    expected = np.array([float(credit) for credit in credits])
    assert (expected > 0).sum() > 100 and (expected == 0).sum() > 100
    np.testing.assert_array_equal(awards > 0, expected > 0)
    np.testing.assert_allclose(awards, expected, atol=1e-6)


@pytest.mark.parametrize(
    # Couple's rate in 2024-25: 301.22 x 52 = 15,663.44 is the threshold.
    "income, credit",
    [
        (15_663.44, 0),
        (15_663.45, 0.006),
        (15_663.43, 0),
        (19_788.33, 0.004),
        (19_788.34, 0),
        (19_788.35, 0),
        (-5.0, 0),
        (0.0, 0),
    ],
)
def test_savings_credit_on_an_entered_income(income, credit):
    people, family, home = trading_couple(Fraction(0), Fraction(5_000), False)
    people[0]["age"] = 80
    family["pension_credit_income"] = income
    simulation = simulate([(people, family, home)], 2024)
    award = simulation.calculate("savings_credit", 2024)[0]
    assert award == pytest.approx(credit, abs=1e-6)
    assert (award > 0) == (credit > 0)
    eligible = simulation.calculate("is_savings_credit_eligible", 2024)[0]
    assert eligible == (income > 15_663.44)


# Single person's weekly standard minimum guarantee and savings credit threshold.
SINGLE_RATES = {
    2015: ("151.20", "126.50"),
    2016: ("155.60", "133.82"),
    2019: ("167.25", "144.38"),
    2023: ("201.05", "174.49"),
    2025: ("227.10", "198.27"),
}


@pytest.mark.parametrize("year", sorted(SINGLE_RATES))
def test_a_single_person_at_the_end_of_savings_credit_in_each_year(year):
    """Four people, one in each nation, at each distance. A neighbour's income
    a penny away changes nobody else's award."""
    guarantee, threshold = (Fraction(rate) * 52 for rate in SINGLE_RATES[year])
    # 60% x (guarantee - threshold) is used up at 40% of 1.5 times as much.
    ends = guarantee + Fraction("1.5") * (guarantee - threshold)
    families, expected = [], []
    for pence in (-2, -1, 0, 1):
        for _ in REGIONS:
            income = {"pension_credit_income": float(ends + pounds(pence))}
            families.append(([{"age": 90}], income, {}))
            expected.append(max(0.0, -0.004 * pence))
    credit = simulate(families, year).calculate("savings_credit", year)
    np.testing.assert_array_equal(credit > 0, np.array(expected) > 0)
    np.testing.assert_allclose(credit, expected, atol=1e-6)


STEEPER_TAPER = {"gov.dwp.pension_credit.savings_credit.rate.phase_out": {"2024": 0.5}}


@pytest.mark.parametrize(
    # 17,313.40 + 989.976 / 50% = 19,293.352.
    "income, credit",
    [(19_293.35, 0.001), (19_293.36, 0)],
)
def test_a_reformed_taper_ends_savings_credit_where_it_says(income, credit):
    people, family, home = trading_couple(Fraction(0), Fraction(5_000), False)
    people[0]["age"] = 80
    family["pension_credit_income"] = income
    simulation = simulate([(people, family, home)], 2024, reform=STEEPER_TAPER)
    award = simulation.calculate("savings_credit", 2024)[0]
    assert award == pytest.approx(credit, abs=1e-6)
    assert (award > 0) == (credit > 0)


class no_deduction_in_scotland(Reform):
    def apply(self):
        ordinary = self.get_variable("pension_credit_self_employment_deductions")

        class pension_credit_self_employment_deductions(Variable):
            value_type = float
            entity = Person
            label = "Notional deductions"
            definition_period = YEAR

            def formula(person, period, parameters):
                amount = ordinary.formulas["0001-01-01"](person, period, parameters)
                return amount * ~person("pays_scottish_income_tax", period)

        self.update_variable(pension_credit_self_employment_deductions)


@pytest.mark.parametrize("reform", [None, no_deduction_in_scotland])
def test_a_reform_for_others_leaves_a_tiny_award(reform):
    """The deduction is 179.40 + 29% x 8,430.69 = 2,624.3001, too large for a
    32-bit number to hold its last digit. Income is 21,000.69 + 2,099.81 -
    2,624.3001 - 520 = 19,956.1999, 0.0001 under 15,956.20 + 4,000."""
    people, family, home = trading_couple(
        Fraction("21000.69"), Fraction("2099.81"), False
    )
    family["additional_minimum_guarantee"] = 4_000
    home["savings"] = 0
    simulation = simulate([(people, family, home)], 2023, reform=reform)
    credit = simulation.calculate("guarantee_credit", 2023)[0]
    assert credit == pytest.approx(0.0001, abs=1e-6)
    assert credit > 0


def test_half_pennies_of_profit_leave_no_trace():
    """12,717.665 + 16,475.235 = 29,192.90 of profit, with notional tax at 20%
    over two allowances of 12,570 and no contributions at 75: 80% x 29,192.90 +
    5,028 - 520 = 27,862.32, which the guarantee is set to."""
    people = [
        {
            "age": 75,
            "self_employment_income": profit,
            "would_claim_marriage_allowance": False,
        }
        for profit in (12_717.665, 16_475.235)
    ]
    income = Fraction("0.8") * Fraction("29192.90") + 5_028 - 520
    assert income == Fraction("27862.32")
    guarantee = {"minimum_guarantee": 27_862.32}
    simulation = simulate([(people, guarantee, {})], 2023)
    assert simulation.calculate("guarantee_credit", 2023)[0] == 0
    assert simulation.calculate("is_guarantee_credit_eligible", 2023)[0]
